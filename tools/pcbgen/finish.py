#!/usr/bin/env python3
"""Finish the connections the autorouter left open, on the bottom layer.

Reads the open connections from a KiCad DRC report (the unconnected-items
section), gives each end a way down to B.Cu (an existing via or
through-hole pad, or a new via beside the pad or track end), then runs a
grid A* router on B.Cu between the two ends. The bottom layer is mostly
empty on this board, so a simple maze router finishes what Freerouting
gives up on.

Usage: python3 finish.py <in.kicad_pcb> <drc.rpt> <out.kicad_pcb>
"""
import heapq, math, os, re, sys
import numpy as np
import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plan
import escape

MM, TOMM = pcbnew.FromMM, pcbnew.ToMM
G = 0.05                     # grid pitch, mm
VIA_D, VIA_DRILL = 0.45, 0.2
EDGE_KEEP = 0.5


def class_of(board, name):
    escape.net_clearance(board, board.FindNet(name).GetNetCode())   # loads the pattern table
    return escape._CLASS_OF.get(name, 'Default')


def width_clear(board, name):
    w, c = plan.NETCLASSES.get(class_of(board, name), plan.NETCLASSES['Default'])[:2]
    return w, c


def parse_report(path):
    """[(netname, (x, y, desc), (x, y, desc))] in board page mm."""
    out = []
    lines = open(path).read().split('\n')
    for i, l in enumerate(lines):
        if not l.startswith('[unconnected_items]'):
            continue
        ends = []
        for l2 in lines[i + 2:i + 4]:
            m = re.match(r'\s+@\(([-\d.]+) mm, ([-\d.]+) mm\): (.*)', l2)
            if m:
                ends.append((float(m.group(1)), float(m.group(2)), m.group(3)))
        if len(ends) == 2:
            n = re.search(r'\[([^\]]+)\]', ends[0][2])
            if n and 'Zone' not in ends[0][2] and 'Zone' not in ends[1][2]:
                out.append((n.group(1), ends[0], ends[1]))
    return out


STITCH = set()   # positions of ground stitching and fence vias: the router may remove one that is in the way


def find_stitch(board):
    """Ground vias with no track on them and not inside a pad are stitching or fence vias."""
    ends = set()
    for t in board.GetTracks():
        if t.GetClass() != 'PCB_VIA' and t.GetNetname() in ('GND', 'ISO_GND'):
            ends.add((t.GetStart().x, t.GetStart().y)); ends.add((t.GetEnd().x, t.GetEnd().y))
    gpads = [p for fp in board.GetFootprints() for p in fp.Pads() if p.GetNetname() in ('GND', 'ISO_GND')]
    for t in board.GetTracks():
        if t.GetClass() == 'PCB_VIA' and t.GetNetname() == 'GND':
            pos = t.GetPosition()
            if (pos.x, pos.y) in ends:
                continue
            if any(p.GetBoundingBox().Contains(pos) for p in gpads):
                continue
            STITCH.add((pos.x, pos.y))


HARD = set()     # keys of copper that existed before autorouting (scripted): never ripped


def tkey(t):
    if t.GetClass() == 'PCB_VIA':
        p = t.GetPosition(); return ('v', p.x // 1000, p.y // 1000)
    a, b = t.GetStart(), t.GetEnd()
    k = sorted([(a.x // 1000, a.y // 1000), (b.x // 1000, b.y // 1000)])
    return ('t', t.GetLayer(), k[0], k[1])


def load_hard(path):
    if path and os.path.exists(path):
        base = pcbnew.LoadBoard(path)
        for t in base.GetTracks():
            HARD.add(tkey(t))


def rippable(t):
    """Ground stitching vias, and autorouted copper of signal nets."""
    if t.GetClass() == 'PCB_VIA' and (t.GetPosition().x, t.GetPosition().y) in STITCH:
        return True
    if t.IsLocked() or t.GetNetname() in escape.PLANE_NETS or t.GetNetname() in ('GND', 'ISO_GND'):
        return False
    return tkey(t) not in HARD


class Grid:
    def __init__(self, board):
        bb = board.GetBoardEdgesBoundingBox()
        self.x0, self.y0 = TOMM(bb.GetX()), TOMM(bb.GetY())
        self.nx = int(TOMM(bb.GetWidth()) / G) + 1
        self.ny = int(TOMM(bb.GetHeight()) / G) + 1
        self.own = np.full((self.ny, self.nx), -1, dtype=np.int32)
        self.soft = np.full((self.ny, self.nx), -1, dtype=np.int32)   # routed copper that may be ripped up
        self.board = board
        # board edge and keep-out areas
        m = int(EDGE_KEEP / G)
        self.own[:m, :] = -2; self.own[-m:, :] = -2; self.own[:, :m] = -2; self.own[:, -m:] = -2

    def ij(self, x, y):
        return int(round((y - self.y0) / G)), int(round((x - self.x0) / G))

    def xy(self, i, j):
        return self.x0 + j * G, self.y0 + i * G

    def mark_rect(self, x0, y0, x1, y1, net):
        i0, j0 = self.ij(x0, y0); i1, j1 = self.ij(x1, y1)
        i0, i1 = max(0, min(i0, i1)), min(self.ny - 1, max(i0, i1))
        j0, j1 = max(0, min(j0, j1)), min(self.nx - 1, max(j0, j1))
        self._mark(np.s_[i0:i1 + 1, j0:j1 + 1], None, net)

    def mark_capsule(self, ax, ay, bx, by, r, net, soft=False):
        x0, x1 = min(ax, bx) - r, max(ax, bx) + r
        y0, y1 = min(ay, by) - r, max(ay, by) + r
        i0, j0 = self.ij(x0, y0); i1, j1 = self.ij(x1, y1)
        i0, j0 = max(0, i0), max(0, j0); i1, j1 = min(self.ny - 1, i1), min(self.nx - 1, j1)
        if i1 < i0 or j1 < j0:
            return
        ys = self.y0 + np.arange(i0, i1 + 1) * G
        xs = self.x0 + np.arange(j0, j1 + 1) * G
        X, Y = np.meshgrid(xs, ys)
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        t = np.clip(((X - ax) * dx + (Y - ay) * dy) / L2, 0, 1) if L2 > 0 else 0
        d2 = (X - ax - t * dx) ** 2 + (Y - ay - t * dy) ** 2
        self._mark(np.s_[i0:i1 + 1, j0:j1 + 1], d2 <= r * r, net, soft)

    def _mark(self, sl, mask, net, soft=False):
        sub = (self.soft if soft else self.own)[sl]
        sel = np.ones(sub.shape, bool) if mask is None else mask
        free = sel & (sub == -1)
        other = sel & (sub != -1) & (sub != net)
        sub[free] = net
        sub[other] = -2
        (self.soft if soft else self.own)[sl] = sub

    def ripcost(self, i, j, net):
        o = self.soft[i, j]
        return 0.0 if o == -1 or o == net else 1.0

    def blocked(self, i, j, net):
        if not (0 <= i < self.ny and 0 <= j < self.nx):
            return True
        o = self.own[i, j]
        return o != -1 and o != net


def build_grid(board, margin, layer=pcbnew.B_Cu, own_clear=0.15):
    """Obstacle grid for one copper layer. margin: half width + own clearance of what is being placed (mm).
    Obstacles whose net class needs more clearance get the difference added."""
    g = Grid(board)
    X = lambda v: TOMM(v)
    cache = {}
    def extra(code):
        if code not in cache:
            try:
                cache[code] = max(0.0, escape.net_clearance(board, code) - own_clear) if code > 0 else 0.0
            except Exception:
                cache[code] = 0.0
        return cache[code]
    for fp in board.GetFootprints():
        for p in fp.Pads():
            through = p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)
            if not (through or p.IsOnLayer(layer)):
                continue
            if not through and abs(fp.GetOrientationDegrees() % 90) > 0.1 or (not through and p.GetShape() == pcbnew.PAD_SHAPE_CIRCLE):
                pass
            n = p.GetNetCode() if p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH else -3
            bb = p.GetBoundingBox()
            r = margin + extra(p.GetNetCode())
            g.mark_rect(X(bb.GetX()) - r, X(bb.GetY()) - r, X(bb.GetRight()) + r, X(bb.GetBottom()) + r, n if n > 0 else -2)
    for t in board.GetTracks():
        if t.GetClass() == 'PCB_VIA':
            p = t.GetPosition()
            g.mark_capsule(X(p.x), X(p.y), X(p.x), X(p.y), TOMM(t.GetWidth()) / 2 + margin + extra(t.GetNetCode()), t.GetNetCode(),
                           soft=rippable(t))
        elif t.GetLayer() == layer:
            a, b = t.GetStart(), t.GetEnd()
            g.mark_capsule(X(a.x), X(a.y), X(b.x), X(b.y), TOMM(t.GetWidth()) / 2 + margin + extra(t.GetNetCode()), t.GetNetCode(),
                           soft=rippable(t))
    # keep-outs: antenna, isolation gap
    P = lambda x, y: (plan.PAGE_X + x, plan.PAGE_Y - y)
    for (x0, y0, x1, y1) in [plan.ANT_KEEPOUT]:
        a, b = P(x0, y0), P(x1, y1)
        g.mark_rect(a[0] - margin, b[1] - margin, b[0] + margin, a[1] + margin, -2)
    return g


def iso_mask(g):
    """True where a non-isolated net may not go (barrier and isolated side)."""
    P = lambda x, y: (plan.PAGE_X + x, plan.PAGE_Y - y)
    m = np.zeros(g.own.shape, bool)
    x0, y0, x1, y1 = plan.ISO_CLEAR
    x0 = plan.ISO_BARRIER_X          # the isolator's logic-side pins sit inside the clearance box
    a, b = P(x0, y0), P(x1, y1)
    i0, j0 = g.ij(a[0], b[1]); i1, j1 = g.ij(b[0], a[1])
    m[max(0, i0):i1 + 1, max(0, j0):j1 + 1] = True
    return m


def astar2(grids, vgrid, net, starts, goals, forbid=None, via_cost=12.0, rip=None):
    """A* over two layers. grids: [F grid, B grid]; vgrid: bool mask where a via may go.
    starts/goals: sets of (layer, i, j). Returns [(layer, i, j), ...]."""
    dirs = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142)]
    gl = list(goals)
    def h(i, j):
        return min(max(abs(i - gi), abs(j - gj)) + 0.4142 * min(abs(i - gi), abs(j - gj)) for _, gi, gj in gl)
    goalset = set(goals)
    openq, cost, came, seen = [], {}, {}, set()
    for (L, i, j) in starts:
        heapq.heappush(openq, (h(i, j), 0.0, L, i, j, -1)); cost[(L, i, j)] = 0.0
    while openq:
        f, c, L, i, j, d = heapq.heappop(openq)
        if (L, i, j) in goalset:
            path = [(L, i, j)]; key = (L, i, j)
            while key in came:
                key = came[key]; path.append(key)
            return path[::-1]
        if (L, i, j) in seen:
            continue
        seen.add((L, i, j))
        if len(seen) > 3000000:
            return None
        g = grids[L]
        moves = []
        for k, (di, dj, w) in enumerate(dirs):
            moves.append((L, i + di, j + dj, k, w + (0.6 if d not in (-1, k) else 0.0)))
        if vgrid[i, j]:
            moves.append((1 - L, i, j, -1, via_cost))
        for (nL, ni, nj, k, w) in moves:
            if not (0 <= ni < g.ny and 0 <= nj < g.nx):
                continue
            if (nL, ni, nj) not in goalset:
                if grids[nL].blocked(ni, nj, net):
                    continue
                if forbid is not None and forbid[ni, nj]:
                    continue
            nc = c + w
            if rip is not None:
                rc = grids[nL].ripcost(ni, nj, net)
                if rc:
                    nc += rip
                elif rip is None:
                    pass
            elif grids[nL].ripcost(ni, nj, net) and (nL, ni, nj) not in goalset:
                continue
            key = (nL, ni, nj)
            if nc < cost.get(key, 1e18):
                cost[key] = nc; came[key] = (L, i, j)
                heapq.heappush(openq, (nc + 1.001 * h(ni, nj), nc, nL, ni, nj, k))
    return None


def simplify(path):
    if len(path) < 3:
        return path
    out = [path[0]]
    for a, b, c in zip(path, path[1:], path[2:]):
        if (b[0] - a[0], b[1] - a[1]) != (c[0] - b[0], c[1] - b[1]):
            out.append(b)
    out.append(path[-1])
    return out


def access(board, net, x, y, desc, obs_cache):
    """A point on B.Cu that connects to this end, adding a via if needed. Returns (x, y) or None."""
    pos = pcbnew.VECTOR2I(MM(x), MM(y))
    if desc.startswith('Via') or desc.startswith('PTH pad') or ' B.Cu' in desc:
        return x, y
    # an escape via of this net close by (escape.py puts one within 3 mm of each pin)
    vias = [t for t in board.GetTracks() if t.GetClass() == 'PCB_VIA' and t.GetNetCode() == net]
    if vias:
        v = min(vias, key=lambda t: (t.GetPosition() - pos).EuclideanNorm())
        if TOMM((v.GetPosition() - pos).EuclideanNorm()) < 3.2:
            return TOMM(v.GetPosition().x), TOMM(v.GetPosition().y)
    # SMD pad or F.Cu track end: drop a via beside it
    key = (round(x, 1), round(y, 1))
    obs = escape.Obstacles(board, pos, 4.0)
    vr = MM(VIA_D / 2)
    best = None
    rmin = 7 if 'Pad' in desc else 0          # no via in an SMD pad
    for r in [x / 10 for x in range(rmin, 30)]:
        for k in range(16 if r > 0 else 1):
            a = 2 * math.pi * k / 16
            v = pcbnew.VECTOR2I(int(pos.x + MM(r * math.cos(a))), int(pos.y + MM(r * math.sin(a))))
            if not obs.via_ok(net, v, vr):
                continue
            if r > 0 and not obs.seg_ok(net, pos, v, MM(0.075), None):
                continue
            best = v
            break
        if best is not None:
            break
    if best is None:
        return None
    if best != pos:
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(pos); t.SetEnd(best); t.SetWidth(MM(0.15)); t.SetLayer(pcbnew.F_Cu); t.SetNetCode(net)
        board.Add(t)
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(best); via.SetWidth(MM(VIA_D)); via.SetDrill(MM(VIA_DRILL))
    via.SetViaType(pcbnew.VIATYPE_THROUGH); via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); via.SetNetCode(net)
    board.Add(via)
    return TOMM(best.x), TOMM(best.y)


def ends_for(board, net, x, y, desc, g):
    """Grid start/goal states for one end: F.Cu items start on F, B.Cu on B, vias and PTH on both."""
    i, j = g.ij(x, y)
    pts = [(i + di, j + dj) for di in (-1, 0, 1) for dj in (-1, 0, 1)]
    if desc.startswith('Via') or desc.startswith('PTH pad'):
        layers = (0, 1)
    elif ' B.Cu' in desc:
        layers = (1,)
    else:
        layers = (0,)
    return {(L, a, b) for L in layers for a, b in pts}


def add_path(board, net, w, g, path, A, B):
    """Turn a grid path into tracks and vias."""
    LAY = [pcbnew.F_Cu, pcbnew.B_Cu]
    new = []
    runs, cur = [], [path[0]]
    for p in path[1:]:
        if p[0] != cur[-1][0]:
            runs.append(cur); cur = [p]
        else:
            cur.append(p)
    runs.append(cur)
    for n, run in enumerate(runs):
        L = run[0][0]
        pts = [g.xy(i, j) for i, j in simplify([(i, j) for _, i, j in run])]
        if n == 0:
            pts[0] = A
        if n == len(runs) - 1:
            pts[-1] = B
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            if abs(x1 - x2) < 1e-6 and abs(y1 - y2) < 1e-6:
                continue
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pcbnew.VECTOR2I(MM(x1), MM(y1))); t.SetEnd(pcbnew.VECTOR2I(MM(x2), MM(y2)))
            t.SetWidth(MM(w)); t.SetLayer(LAY[L]); t.SetNetCode(net)
            board.Add(t); new.append(t)
        if n < len(runs) - 1:
            x, y = pts[-1]
            via = pcbnew.PCB_VIA(board)
            via.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); via.SetWidth(MM(VIA_D)); via.SetDrill(MM(VIA_DRILL))
            via.SetViaType(pcbnew.VIATYPE_THROUGH); via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); via.SetNetCode(net)
            board.Add(via); new.append(via)
    return new


RIP = 0.0      # rip-up and reroute: experimental, diverges on this board; 0 turns it off


def rip_conflicts(board, net, new, clear):
    """Remove autorouted tracks and vias of other nets that the new copper overlaps."""
    victims = set()
    others = [t for t in board.GetTracks() if t.GetNetCode() != net and rippable(t)]
    for n in new:
        layers = [pcbnew.F_Cu, pcbnew.B_Cu] if n.GetClass() == 'PCB_VIA' else [n.GetLayer()]
        r = TOMM(n.GetWidth()) / 2
        bb = n.GetBoundingBox(); bb.Inflate(MM(1.5))
        for t in others:
            if t in victims or not bb.Intersects(t.GetBoundingBox()):
                continue
            for L in layers:
                if t.GetClass() != 'PCB_VIA' and t.GetLayer() != L:
                    continue
                gap = MM(max(clear, escape.net_clearance(board, t.GetNetCode())))
                if n.GetClass() == 'PCB_VIA':
                    hit = t.GetEffectiveShape(L).Collide(n.GetPosition(), MM(r) + gap)
                else:
                    hit = t.GetEffectiveShape(L).Collide(pcbnew.SEG(n.GetStart(), n.GetEnd()), MM(r) + gap)
                if hit:
                    victims.add(t); break
    nets = [t.GetNetCode() if not (t.GetClass() == 'PCB_VIA' and (t.GetPosition().x, t.GetPosition().y) in STITCH) else 0
            for t in victims]
    for t in victims:
        board.Remove(t)
    return nets


def cleanup(board):
    """Remove autorouted tracks and vias left with a loose end after rip-up."""
    removed = 0
    while True:
        pads = {}
        for fp in board.GetFootprints():
            for p in fp.Pads():
                pads.setdefault(p.GetNetCode(), []).append(p)
        tracks = list(board.GetTracks())
        bynet = {}
        for t in tracks:
            bynet.setdefault(t.GetNetCode(), []).append(t)
        def touches(pt, layer, net, me):
            for p in pads.get(net, []):
                if p.IsOnLayer(layer) and p.HitTest(pt):
                    return True
            for o in bynet.get(net, []):
                if o is me:
                    continue
                if o.GetClass() == 'PCB_VIA':
                    if (o.GetPosition() - pt).EuclideanNorm() <= o.GetWidth() // 2:
                        return True
                elif o.GetLayer() == layer and o.HitTest(pt, 0):
                    return True
            return False
        dead = []
        for t in tracks:
            if not rippable(t) or (t.GetClass() == 'PCB_VIA' and (t.GetPosition().x, t.GetPosition().y) in STITCH):
                continue
            if t.GetClass() == 'PCB_VIA':
                pos = t.GetPosition()
                if not any(touches(pos, L, t.GetNetCode(), t) for L in (pcbnew.F_Cu, pcbnew.B_Cu)):
                    dead.append(t)
            elif not touches(t.GetStart(), t.GetLayer(), t.GetNetCode(), t) or not touches(t.GetEnd(), t.GetLayer(), t.GetNetCode(), t):
                dead.append(t)
        if not dead:
            return removed
        for t in dead:
            board.Remove(t)
        removed += len(dead)


def anchors(board, code):
    """(item, x, y, desc) anchor points of a net's copper, desc in DRC-report style."""
    out = []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetNetCode() == code:
                q = p.GetPosition()
                kind = 'PTH pad' if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH else 'Pad'
                lay = 'B.Cu' if (p.IsOnLayer(pcbnew.B_Cu) and not p.IsOnLayer(pcbnew.F_Cu)) else 'F.Cu'
                out.append((p, TOMM(q.x), TOMM(q.y), f'{kind} {p.GetNumber()} [{p.GetNetname()}] of {fp.GetReference()} on {lay}'))
    for t in board.GetTracks():
        if t.GetNetCode() != code:
            continue
        if t.GetClass() == 'PCB_VIA':
            q = t.GetPosition(); out.append((t, TOMM(q.x), TOMM(q.y), f'Via [{t.GetNetname()}] on F.Cu - B.Cu'))
        else:
            lay = board.GetLayerName(t.GetLayer())
            for q in (t.GetStart(), t.GetEnd()):
                out.append((t, TOMM(q.x), TOMM(q.y), f'Track [{t.GetNetname()}] on {lay}, length 0'))
    return out


def clusters(board, code):
    """Connected groups of a net's copper (zones ignored): list of lists of anchors."""
    an = anchors(board, code)
    items = list({id(a[0]): a[0] for a in an}.values())
    idx = {id(it): i for i, it in enumerate(items)}
    parent = list(range(len(items)))
    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]; i = parent[i]
        return i
    def union(i, j):
        parent[find(i)] = find(j)
    def layers(it):
        if it.GetClass() == 'PCB_VIA':
            return {pcbnew.F_Cu, pcbnew.B_Cu}
        if it.GetClass() == 'PAD':
            return {L for L in (pcbnew.F_Cu, pcbnew.B_Cu) if it.IsOnLayer(L)}
        return {it.GetLayer()}
    for a in an:
        it, x, y = a[0], a[1], a[2]
        pt = pcbnew.VECTOR2I(MM(x), MM(y))
        for o in items:
            if o is it or find(idx[id(o)]) == find(idx[id(it)]):
                continue
            if not (layers(o) & layers(it)):
                continue
            if o.GetClass() == 'PCB_VIA':
                hit = (o.GetPosition() - pt).EuclideanNorm() <= o.GetWidth() // 2 + 1000
            elif o.GetClass() == 'PAD':
                hit = o.HitTest(pt)
            else:
                hit = o.HitTest(pt, 1000)
            if hit:
                union(idx[id(o)], idx[id(it)])
    groups = {}
    for a in an:
        groups.setdefault(find(idx[id(a[0])]), []).append(a)
    return list(groups.values())


def repairs(board, code):
    """Connections (name, endA, endB) that join a net's groups again, nearest pairs first."""
    gs = clusters(board, code)
    out = []
    while len(gs) > 1:
        best = None
        for a in gs[0]:
            for g in gs[1:]:
                for c in g:
                    d = (a[1] - c[1]) ** 2 + (a[2] - c[2]) ** 2
                    if best is None or d < best[0]:
                        best = (d, a, c, g)
        _, a, c, g = best
        name = a[0].GetNetname()
        out.append((name, a[1:], c[1:]))
        gs[0] = gs[0] + g; gs.remove(g)
    return out


def main(src, rpt, dst, base=None):
    b = pcbnew.LoadBoard(src)
    find_stitch(b)
    load_hard(base)
    todo = parse_report(rpt)
    done, failed = 0, []
    ripped_total = 0
    todo = list(todo)
    ripcount = {}
    attempts = 0
    while todo and attempts < 120:
        name, ea, eb = todo.pop(0)
        attempts += 1
        ni = b.FindNet(name)
        if ni is None:
            failed.append(name); continue
        net = ni.GetNetCode()
        if False and name in plan.FANOUT:
            # plane net: a via beside each loose end reaches the plane
            ok = True
            for e in (ea, eb):
                if not (e[2].startswith('Via') or e[2].startswith('PTH')):
                    vias_before = len([t for t in b.GetTracks() if t.GetClass() == 'PCB_VIA'])
                    if access_new(b, net, *e) is None:
                        ok = False
            if ok:
                done += 1
            else:
                failed.append(f'{name} (no via room)')
            continue
        w, c = width_clear(b, name)
        c = max(c, 0.15)
        m = w / 2 + c + 0.03                     # 0.03: grid rounding
        gF, gB = build_grid(b, m, pcbnew.F_Cu, c), build_grid(b, m, pcbnew.B_Cu, c)
        vm = VIA_D / 2 + c + 0.03
        vF, vB = build_grid(b, vm, pcbnew.F_Cu, c), build_grid(b, vm, pcbnew.B_Cu, c)
        vgrid = (vF.own == -1) & (vB.own == -1)   # not on top of copper, not even our own
        vsoft = ((vF.soft == -1) | (vF.soft == net)) & ((vB.soft == -1) | (vB.soft == net))
        forbid = iso_mask(gB) if class_of(b, name) != 'ISO' else None
        for e in (ea, eb):
            m_ = re.match(r'(?:PTH )?[Pp]ad (\S+) \[[^\]]*\] of (\S+)', e[2])
            if m_:
                fp = b.FindFootprintByReference(m_.group(2))
                for q in (fp.Pads() if fp else []):
                    if q.GetNumber() == m_.group(1):
                        bb = q.GetBoundingBox()
                        for gg, lay in ((gF, pcbnew.F_Cu), (gB, pcbnew.B_Cu)):
                            if q.IsOnLayer(lay):
                                i0, j0 = gg.ij(TOMM(bb.GetX()), TOMM(bb.GetY())); i1, j1 = gg.ij(TOMM(bb.GetRight()), TOMM(bb.GetBottom()))
                                gg.own[max(0, i0):i1 + 1, max(0, j0):j1 + 1] = net
        S = ends_for(b, net, ea[0], ea[1], ea[2], gB)
        T = ends_for(b, net, eb[0], eb[1], eb[2], gB)
        path = astar2([gF, gB], vgrid & vsoft, net, S, T, forbid)
        ripped = False
        if not path and RIP and ripcount.get(name, 0) < 4:
            path = astar2([gF, gB], vgrid, net, S, T, forbid, rip=RIP * (1 + ripcount.get(name, 0)))
            ripped = True
        if not path:
            failed.append(name); continue
        new = add_path(b, net, w, gB, path, (ea[0], ea[1]), (eb[0], eb[1]))
        if ripped:
            victims = rip_conflicts(b, net, new, c)
            ripped_total += len(victims)
            for vnet in {v for v in victims if v > 0}:
                vname = b.GetNetInfo().GetNetItem(vnet).GetNetname()
                ripcount[vname] = ripcount.get(vname, 0) + 1
                cleanup(b)
                todo.extend(repairs(b, vnet))
        done += 1
    removed = cleanup(b)
    b.Save(dst)
    print(f'finish: {done} of {len(todo)} connections routed, {ripped_total} tracks ripped up, {removed} dangling removed'
          + (f'; failed: {", ".join(failed)}' if failed else ''))


def access_new(board, net, x, y, desc):
    """Always place a new via beside a pad or track end (plane nets)."""
    pos = pcbnew.VECTOR2I(MM(x), MM(y))
    obs = escape.Obstacles(board, pos, 4.0)
    rmin = 7 if 'Pad' in desc else 0
    for r in [q / 10 for q in range(rmin, 30)]:
        for k in range(16 if r > 0 else 1):
            a = 2 * math.pi * k / 16
            v = pcbnew.VECTOR2I(int(pos.x + MM(r * math.cos(a))), int(pos.y + MM(r * math.sin(a))))
            if not obs.via_ok(net, v, MM(VIA_D / 2)):
                continue
            if r > 0 and not obs.seg_ok(net, pos, v, MM(0.15), None):
                continue
            if r > 0:
                t = pcbnew.PCB_TRACK(board)
                t.SetStart(pos); t.SetEnd(v); t.SetWidth(MM(0.3)); t.SetLayer(pcbnew.F_Cu); t.SetNetCode(net)
                board.Add(t)
            via = pcbnew.PCB_VIA(board)
            via.SetPosition(v); via.SetWidth(MM(VIA_D)); via.SetDrill(MM(VIA_DRILL))
            via.SetViaType(pcbnew.VIATYPE_THROUGH); via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); via.SetNetCode(net)
            board.Add(via)
            return v
    return None


if __name__ == '__main__':
    main(*sys.argv[1:5])
