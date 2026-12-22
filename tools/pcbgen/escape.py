#!/usr/bin/env python3
"""Escape fine-pitch IC pins to vias before autorouting.

Freerouting gives up on the 0.4 mm pitch QFNs (ESP32-S3, SX1262, W5500):
there is no room to drop a via beside a pin once the decoupling parts
are placed. This places, for each signal pin whose net leaves the
IC's neighbourhood, a short straight stub out from the pin and a via at
its end, staggered in two or three rows so neighbouring vias clear each
other. The router then finishes on the bottom layer.

Usage: python3 escape.py <in.kicad_pcb> <out.kicad_pcb>
"""
import math, sys, os
import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plan

MM, TOMM = pcbnew.FromMM, pcbnew.ToMM
ICS = plan.ESCAPE_ICS if hasattr(plan, 'ESCAPE_ICS') else ['U201', 'U301', 'U402']
ROW_D = [0.9, 1.7, 2.5]            # preferred via distance per row, mm
FAN = 0.5                          # extra sideways spread of the vias, per mm along the side
KNEE = 0.5                         # straight run out of the pad before turning, mm
TRACK_W = 0.15
VIA_D, VIA_DRILL = 0.45, 0.2           # JLC standard price: 0.2 drill needs a 0.45 pad
FAR = 2.5                          # nets whose nearest other pad is closer than this stay on top
NO_ESCAPE_CLASSES = ('RF50', 'ETH100', 'HV24', 'ISO')
NO_ESCAPE_NETS = ('XTAL', 'DCC_SW', 'VR_PA', 'VREG')   # substrings: crystal and switcher nodes stay short on top
PLANE_NETS = set(plan.FANOUT) | {'GND', 'ISO_GND'}


_CLASS_OF = None


def net_class(board, code):
    net_clearance(board, code)
    return _CLASS_OF.get(board.GetNetInfo().GetNetItem(code).GetNetname(), 'Default')

def net_clearance(board, code):
    """Net class clearance of a net in mm, from the project file's net class patterns."""
    global _CLASS_OF
    if _CLASS_OF is None:
        import json
        pro = os.path.splitext(board.GetFileName())[0] + '.kicad_pro'
        try:
            pats = json.load(open(pro)).get('net_settings', {}).get('netclass_patterns') or []
        except OSError:
            pats = []
        import re
        _CLASS_OF = {re.sub(r'\\(.)', r'\1', q['pattern']): q['netclass'] for q in pats}   # patterns are regex-escaped
    name = board.GetNetInfo().GetNetItem(code).GetNetname()
    cls = _CLASS_OF.get(name, 'Default')
    return plan.NETCLASSES.get(cls, plan.NETCLASSES['Default'])[1]


class Obstacles:
    """Copper of other nets near one IC: (net, shape, layers, owner)."""
    def __init__(self, board, centre, radius):
        self.board = board
        self.clr = {}
        self.items = []
        R = MM(radius)
        near = lambda pos: abs(pos.x - centre.x) < R and abs(pos.y - centre.y) < R
        for fp in board.GetFootprints():
            for p in fp.Pads():
                if not near(p.GetPosition()):
                    continue
                through = p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)
                if p.IsOnLayer(pcbnew.F_Cu):
                    self.items.append((p.GetNetCode(), p.GetEffectiveShape(pcbnew.F_Cu), 'F', p))
                if p.IsOnLayer(pcbnew.B_Cu) or through:
                    self.items.append((p.GetNetCode(), p.GetEffectiveShape(pcbnew.B_Cu), 'B', p))
        for t in board.GetTracks():
            pos = t.GetPosition() if t.GetClass() == 'PCB_VIA' else t.GetStart()
            if not near(pos):
                continue
            self.add(t)

    def add(self, t):
        if t.GetClass() == 'PCB_VIA':
            self.items.append((t.GetNetCode(), t.GetEffectiveShape(pcbnew.F_Cu), 'FB', None))
        else:
            self.items.append((t.GetNetCode(), t.GetEffectiveShape(t.GetLayer()), 'F' if t.GetLayer() == pcbnew.F_Cu else 'B', None))

    def c(self, net):
        if net not in self.clr:
            self.clr[net] = net_clearance(self.board, net)
        return self.clr[net]

    def gap(self, a, b):
        return MM(max(self.c(a), self.c(b), 0.15) + 0.01)

    def seg_ok(self, net, a, b, hw, skip):
        seg = pcbnew.SEG(a, b)
        for n, sh, lay, owner in self.items:
            if n != net and 'F' in lay and owner is not skip and sh.Collide(seg, hw + self.gap(net, n)):
                return False
        return True

    def via_ok(self, net, pos, r):
        for n, sh, lay, owner in self.items:
            if n != net and sh.Collide(pos, r + self.gap(net, n)):
                return False
        return True


def candidates(pp, ux, uy, d_pref, lat_pref):
    """Escape paths to via spots in the ring, closest to the preferred spot first.

    Vias go in three staggered rows (every third pin per row) and fan out
    sideways, so the tracks of the inner rows pass between outer-row vias.
    """
    out = []
    for d in [x / 100 for x in range(90, 341, 10)]:
        for lat in [x / 100 for x in range(-220, 221, 10)]:
            if abs(lat) > 1.2 * (d - KNEE) + 0.01:
                continue
            P = lambda a, l: pcbnew.VECTOR2I(int(pp.x + MM(ux * a - uy * l)), int(pp.y + MM(uy * a + ux * l)))
            path = [pp, P(KNEE, 0), P(d, lat)]
            out.append((abs(d - d_pref) + abs(lat - lat_pref), path))
    return [p for _, p in sorted(out, key=lambda t: t[0])]


def main(src, dst):
    b = pcbnew.LoadBoard(src)
    b.BuildConnectivity()
    edge = b.GetBoardEdgesBoundingBox()
    placed = 0
    skipped = []
    for ref in ICS:
        fp = b.FindFootprintByReference(ref)
        if fp is None:
            continue
        c = fp.GetPosition()
        obs = Obstacles(b, c, 9.0)
        pads = sorted(fp.Pads(), key=lambda q: int(q.GetNumber()) if q.GetNumber().isdigit() else 0)
        # position of each pad along its side, for the row and fan pattern
        def side_of(q):
            d = q.GetPosition() - c
            return ('x', math.copysign(1, d.x)) if abs(d.x) > abs(d.y) else ('y', math.copysign(1, d.y))
        sides = {}
        for q in pads:
            if q.GetSize().x == q.GetSize().y and q.GetSize().x > MM(1.5):
                continue
            sides.setdefault(side_of(q), []).append(q)
        slot = {}
        for key, qs in sides.items():
            along = (lambda q: q.GetPosition().y) if key[0] == 'x' else (lambda q: q.GetPosition().x)
            qs.sort(key=along)
            mid = sum(along(q) for q in qs) / len(qs)
            for i, q in enumerate(qs):
                slot[q.GetNumber()] = (i, TOMM(along(q) - mid))
        def has_via(q):
            pos = q.GetPosition()
            return any(t.GetClass() == 'PCB_VIA' and t.GetNetCode() == q.GetNetCode()
                       and TOMM((t.GetPosition() - pos).EuclideanNorm()) < 1.6 for t in b.GetTracks())
        # power pins whose plane fanout found no room go first, then signals
        order = [q for q in pads if q.GetNetname() in plan.FANOUT and not has_via(q)] + \
                [q for q in pads if q.GetNetname() not in PLANE_NETS]
        for p in order:
            name = p.GetNetname()
            if not name or name.startswith('unconnected') or name in ('GND', 'ISO_GND'):
                continue
            if net_class(b, p.GetNetCode()) in NO_ESCAPE_CLASSES or any(k in name for k in NO_ESCAPE_NETS):
                continue
            plane = name in plan.FANOUT
            if p.GetSize().x == p.GetSize().y and p.GetSize().x > MM(1.5):
                continue           # exposed pad
            net = p.GetNetCode()
            if any(t.GetNetCode() == net and t.GetClass() != 'PCB_VIA' and (p.HitTest(t.GetStart()) or p.HitTest(t.GetEnd()))
                   for t in b.GetTracks()):
                continue
            others = [q for f in b.GetFootprints() for q in f.Pads() if q.GetNetCode() == net and q.GetParent().GetReference() != ref]
            pp = p.GetPosition()
            if not plane:
                if not others:
                    continue
                if min(math.hypot(TOMM(q.GetPosition().x - pp.x), TOMM(q.GetPosition().y - pp.y)) for q in others) < FAR:
                    continue
            dx, dy = pp.x - c.x, pp.y - c.y
            ux, uy = (math.copysign(1, dx), 0) if abs(dx) > abs(dy) else (0, math.copysign(1, dy))
            tw = 0.25 if plane else TRACK_W
            hw, vr = MM(tw / 2), MM(VIA_D / 2)
            done = False
            i, off = slot.get(p.GetNumber(), (0, 0.0))
            d_pref = ROW_D[i % 3]
            # +lat maps to board +y on left/right sides (times ux) and board -x on top/bottom (times uy)
            lat_pref = FAN * off * (ux if ux != 0 else -uy)
            for path in candidates(pp, ux, uy, d_pref, lat_pref):
                v = path[-1]
                if not edge.Contains(v):
                    continue
                if not obs.via_ok(net, v, vr):
                    continue
                if not all(obs.seg_ok(net, a, z, hw, p) for a, z in zip(path, path[1:]) if a != z):
                    continue
                for a, z in zip(path, path[1:]):
                    if a.x == z.x and a.y == z.y:
                        continue
                    t = pcbnew.PCB_TRACK(b)
                    t.SetStart(a); t.SetEnd(z); t.SetWidth(MM(tw)); t.SetLayer(pcbnew.F_Cu); t.SetNetCode(net); t.SetLocked(True)
                    b.Add(t); obs.add(t)
                via = pcbnew.PCB_VIA(b)
                via.SetPosition(v); via.SetWidth(MM(VIA_D)); via.SetDrill(MM(VIA_DRILL))
                via.SetViaType(pcbnew.VIATYPE_THROUGH); via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); via.SetNetCode(net); via.SetLocked(True)
                b.Add(via); obs.add(via)
                placed += 1; done = True
                break
            if not done:
                skipped.append(f'{ref}.{p.GetNumber()}')
    links = 0
    for fp in b.GetFootprints():
        pads = [q for q in fp.Pads() if q.GetNetCode() > 0 and q.IsOnLayer(pcbnew.F_Cu)
                and q.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and not q.GetNetname().startswith('unconnected')]
        for i, q1 in enumerate(pads):
            for q2 in pads[i + 1:]:
                if q1.GetNetCode() != q2.GetNetCode() or q1.GetNumber() == q2.GetNumber():
                    continue
                a, z = q1.GetPosition(), q2.GetPosition()
                if math.hypot(TOMM(a.x - z.x), TOMM(a.y - z.y)) > 0.9:
                    continue
                w = min(TOMM(min(q1.GetSize().x, q1.GetSize().y)), TOMM(min(q2.GetSize().x, q2.GetSize().y)), 0.25)
                t = pcbnew.PCB_TRACK(b)
                t.SetStart(a); t.SetEnd(z); t.SetWidth(MM(w)); t.SetLayer(pcbnew.F_Cu); t.SetNetCode(q1.GetNetCode())
                b.Add(t); links += 1
    b.Save(dst)
    print(f'escape: {links} adjacent-pin links')
    print(f'escape: {placed} pin vias' + (f', no room at {" ".join(skipped)}' if skipped else ''))


if __name__ == '__main__':
    main(*sys.argv[1:3])
