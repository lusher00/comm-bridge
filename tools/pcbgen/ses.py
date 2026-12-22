"""Import a Specctra session (.ses) into a board without the KiCad GUI.

KiCad 7's pcbnew.ImportSpecctraSES only works inside the editor, so this
reads the routes itself. Like KiCad's importer, it keeps the board's own tracks
and adds the session's new wiring.
"""
import re, pcbnew

def parse(text):
    toks = re.findall(r'"[^"]*"|\(|\)|[^\s()"]+', text)
    stack, cur = [], []
    for t in toks:
        if t == '(':
            stack.append(cur); cur = []
        elif t == ')':
            done = cur; cur = stack.pop(); cur.append(done)
        else:
            cur.append(t.strip('"'))
    return cur[0]

def find(node, key):
    for n in node:
        if isinstance(n, list) and n and n[0] == key:
            yield n

def load(board, path):
    s = parse(open(path).read())
    routes = next(find(s, 'routes'))
    res = next(find(routes, 'resolution'))
    scale = {'um': 1000, 'mm': 1000000, 'mil': 25400}[res[1]] / float(res[2])  # nm per unit
    # Keep the board's own tracks (scripted RF lines, fanout) and add only new
    # wiring: the session echoes prerouted copper back, sometimes clipped.
    def key(kind, *v):
        return (kind,) + tuple(int(round(x / 1000.0)) for x in v[:-1]) + (v[-1],)
    seen = set()
    for t in board.GetTracks():
        if t.GetClass() == 'PCB_VIA':
            p = t.GetPosition(); seen.add(key('v', p.x, p.y, 0))
        else:
            a, c = t.GetStart(), t.GetEnd()
            seen.add(key('t', a.x, a.y, c.x, c.y, t.GetLayer())); seen.add(key('t', c.x, c.y, a.x, a.y, t.GetLayer()))
    layers = {board.GetLayerName(l): l for l in range(pcbnew.PCB_LAYER_ID_COUNT)}
    pt = lambda x, y: pcbnew.VECTOR2I(int(round(float(x) * scale)), int(round(-float(y) * scale)))
    ntr = nvia = 0
    net_out = next(find(routes, 'network_out'))
    for net in find(net_out, 'net'):
        ni = board.FindNet(net[1])
        for w in find(net, 'wire'):
            p = next(find(w, 'path'))
            layer, width, xy = layers[p[1]], int(round(float(p[2]) * scale)), p[3:]
            pts = [pt(xy[i], xy[i + 1]) for i in range(0, len(xy) - 1, 2)]
            for a, b in zip(pts, pts[1:]):
                if key('t', a.x, a.y, b.x, b.y, layer) in seen or (a.x == b.x and a.y == b.y):
                    continue
                t = pcbnew.PCB_TRACK(board)
                t.SetStart(a); t.SetEnd(b); t.SetWidth(width); t.SetLayer(layer)
                if ni: t.SetNet(ni)
                board.Add(t); ntr += 1
        for v in find(net, 'via'):
            m = re.search(r'_(\d+):(\d+)_um', v[1])
            d, dr = (int(m.group(1)) * 1000, int(m.group(2)) * 1000) if m else (600000, 300000)
            vp = pt(v[2], v[3])
            if key('v', vp.x, vp.y, 0) in seen:
                continue
            via = pcbnew.PCB_VIA(board)
            via.SetPosition(vp); via.SetWidth(d); via.SetDrill(dr)
            via.SetViaType(pcbnew.VIATYPE_THROUGH); via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            if ni: via.SetNet(ni)
            board.Add(via); nvia += 1
    return ntr, nvia
