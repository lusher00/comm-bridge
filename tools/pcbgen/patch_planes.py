#!/usr/bin/env python3
"""Give stranded plane-net pads a via to their plane, after routing.

Usage: python3 patch_planes.py <in.kicad_pcb> <out.kicad_pcb> [REF.PAD ...]

Finds pads of plane nets (plan.FANOUT) that sit only in a copper-pour island with no via,
plus any pads named on the command line, and searches outward from each pad for a 0.45/0.2
via spot with a straight stub, checked against the board's real copper shapes.
Run zone fill and DRC in a fresh process afterwards.
"""
import math, os, sys
import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plan

MM = pcbnew.FromMM
CL = 0.2           # clearance used for every check (covers the 0.2 mm USB / Ethernet classes)
EDGE = 0.35
VIA, DRILL, STUB = 0.45, 0.2, 0.25
PLANE_LAYER = {'In1.Cu': pcbnew.In1_Cu, 'In2.Cu': pcbnew.In2_Cu}


def bxy(p):
    return (pcbnew.ToMM(p.x) - 50, 150 - pcbnew.ToMM(p.y))


def kxy(x, y):
    return pcbnew.VECTOR2I(MM(x + 50), MM(150 - y))


def stranded_pads(b):
    out = []
    pads_by_net = {}
    for f in b.GetFootprints():
        for p in f.Pads():
            pads_by_net.setdefault(p.GetNetCode(), []).append((f.GetReference(), p))
    for z in b.Zones():
        if z.GetIsRuleArea() or z.GetNetname() not in plan.FANOUT:
            continue
        lyr = z.GetLayer()
        if lyr not in (pcbnew.F_Cu, pcbnew.B_Cu):
            continue
        net = z.GetNetCode()
        anchors = [t.GetPosition() for t in b.GetTracks() if t.GetClass() == 'PCB_VIA' and t.GetNetCode() == net]
        anchors += [p.GetPosition() for _, p in pads_by_net.get(net, []) if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
        polys = z.GetFilledPolysList(lyr)
        for i in range(polys.OutlineCount()):
            o = polys.Outline(i)
            if any(o.PointInside(a) for a in anchors):
                continue
            for ref, p in pads_by_net.get(net, []):
                if p.IsOnLayer(lyr) and o.PointInside(p.GetPosition()):
                    out.append((ref, p))
    return out


def main(src, dst, extra):
    b = pcbnew.LoadBoard(src)
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    todo = stranded_pads(b)
    for name in extra:
        ref, num = name.split('.')
        todo.append((ref, fps[ref].FindPadByNumber(num)))
    seen = set()
    todo = [(r, p) for r, p in todo if not ((r, p.GetNumber()) in seen or seen.add((r, p.GetNumber())))]

    items = []      # (netcode, item) for copper on F/B
    for t in b.GetTracks():
        items.append(t)
    for f in b.GetFootprints():
        for p in f.Pads():
            items.append(p)
    no_via = []
    for z in list(b.Zones()) + [z for f in b.GetFootprints() for z in f.Zones()]:
        if z.GetIsRuleArea() and z.GetDoNotAllowVias():
            no_via.append(z)
    planes = {}
    for z in b.Zones():
        if not z.GetIsRuleArea() and z.GetLayer() in PLANE_LAYER.values():
            planes.setdefault(z.GetNetname(), []).append(z)
    bw, bh = plan.BOARD_W, plan.BOARD_H

    def clear(shape_item, layers, net):
        for lyr in layers:
            s = shape_item.GetEffectiveShape(lyr)
            for it in items:
                if it.GetNetCode() == net or not it.IsOnLayer(lyr):
                    continue
                if it.GetEffectiveShape(lyr).Collide(s, MM(CL)):
                    return False
        return True

    def width(name):
        return STUB if name in plan.FANOUT else 0.15

    def knees(ref, pad, px, py):
        # straight out of a fine-pitch IC pin first (away from the part centre), then to the via
        yield None
        f = fps[ref]
        cx, cy = bxy(f.GetPosition())
        dx, dy = px - cx, py - cy
        if abs(dx) > abs(dy):
            ux, uy = (1 if dx > 0 else -1), 0
        else:
            ux, uy = 0, (1 if dy > 0 else -1)
        for d in (0.5, 0.7, 0.9):
            yield (px + ux * d, py + uy * d)

    added = []
    for ref, pad in todo:
        net = pad.GetNetCode(); name = pad.GetNetname()
        plane = plan.FANOUT.get(name, (None,))[0]
        px, py = bxy(pad.GetPosition())
        found = None
        for r20 in range(10, 61):
            r = r20 / 20
            for a in range(0, 360, 5):
                x, y = px + r * math.cos(math.radians(a)), py + r * math.sin(math.radians(a))
                if not (EDGE + VIA / 2 < x < bw - EDGE - VIA / 2 and EDGE + VIA / 2 < y < bh - EDGE - VIA / 2):
                    continue
                pos = kxy(x, y)
                if any(z.Outline().Contains(pos) for z in no_via):
                    continue
                if plane and not any(z.GetFilledPolysList(z.GetLayer()).Contains(pos) for z in planes.get(name, [])):
                    continue
                v = pcbnew.PCB_VIA(b); v.SetPosition(pos); v.SetWidth(MM(VIA)); v.SetDrill(MM(DRILL))
                v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNetCode(net)
                if not clear(v, (pcbnew.F_Cu, pcbnew.B_Cu), net):
                    continue
                lyr = pcbnew.F_Cu if pad.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu
                ok = None
                for knee in knees(ref, pad, px, py):
                    pts = [pad.GetPosition()] + ([kxy(*knee)] if knee else []) + [pos]
                    ts = []
                    for a_, c_ in zip(pts, pts[1:]):
                        t = pcbnew.PCB_TRACK(b); t.SetStart(a_); t.SetEnd(c_)
                        t.SetWidth(MM(width(name))); t.SetLayer(lyr); t.SetNetCode(net)
                        ts.append(t)
                    if all(clear(t, (lyr,), net) for t in ts):
                        ok = ts
                        break
                if not ok:
                    continue
                found = (v, ok, x, y)
                break
            if found:
                break
        if not found:
            print(f'patch: no via spot for {ref}.{pad.GetNumber()} ({name})')
            continue
        v, ts, x, y = found
        v.SetLocked(True); b.Add(v); items.append(v)
        for t in ts:
            t.SetLocked(True); b.Add(t); items.append(t)
        added.append(f'{ref}.{pad.GetNumber()}')
    b.Save(dst)
    print(f'patch: {len(added)} pads given a plane via: {" ".join(added)}')


def bridge(src, dst, pairs, width=0.3):
    """Join pad pairs ('REF.PAD:REF.PAD') with a via beside each pad and a B.Cu link (straight or one bend)."""
    b = pcbnew.LoadBoard(src)
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    items = list(b.GetTracks()) + [p for f in b.GetFootprints() for p in f.Pads()]
    no_via = [z for z in b.Zones() if z.GetIsRuleArea() and z.GetDoNotAllowVias()]

    def clear(it_new, lyr, net):
        s_ = it_new.GetEffectiveShape(lyr)
        return not any(it.GetNetCode() != net and it.IsOnLayer(lyr) and it.GetEffectiveShape(lyr).Collide(s_, MM(CL))
                       for it in items)

    def mk_track(a, c, lyr, net, w):
        t = pcbnew.PCB_TRACK(b); t.SetStart(kxy(*a)); t.SetEnd(kxy(*c)); t.SetWidth(MM(w)); t.SetLayer(lyr); t.SetNetCode(net)
        return t

    def via_spots(pad):
        net = pad.GetNetCode(); px, py = bxy(pad.GetPosition())
        lyr = pcbnew.F_Cu if pad.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu
        out = []
        for r20 in range(10, 61):
            r = r20 / 20
            for a in range(0, 360, 10):
                x, y = px + r * math.cos(math.radians(a)), py + r * math.sin(math.radians(a))
                pos = kxy(x, y)
                if any(z.Outline().Contains(pos) for z in no_via):
                    continue
                v = pcbnew.PCB_VIA(b); v.SetPosition(pos); v.SetWidth(MM(VIA)); v.SetDrill(MM(DRILL))
                v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNetCode(net)
                if not (clear(v, pcbnew.F_Cu, net) and clear(v, pcbnew.B_Cu, net)):
                    continue
                st = mk_track((px, py), (x, y), lyr, net, width)
                if lyr == pcbnew.F_Cu and not clear(st, lyr, net):
                    continue
                out.append(((x, y), v, st))
        return out

    for pair in pairs:
        (ra, na), (rb, nb) = [q.split('.') for q in pair.split(':')]
        pa, pb = fps[ra].FindPadByNumber(na), fps[rb].FindPadByNumber(nb)
        net = pa.GetNetCode()
        ca, cb = via_spots(pa), via_spots(pb)
        best = None
        for (xa, va, sa) in ca:
            for (xb, vb, sb) in cb:
                L = math.dist(xa, xb)
                if best and L >= best[0]:
                    continue
                for knee in (None, (xa[0], xb[1]), (xb[0], xa[1])):
                    pts = [xa] + ([knee] if knee else []) + [xb]
                    ts = [mk_track(p, q, pcbnew.B_Cu, net, width) for p, q in zip(pts, pts[1:]) if p != q]
                    if all(clear(t, pcbnew.B_Cu, net) for t in ts):
                        best = (L, va, sa, vb, sb, ts)
                        break
        if not best:
            print(f'bridge: no B.Cu link for {pair}')
            continue
        _, va, sa, vb, sb, ts = best
        for it in [va, sa, vb, sb] + ts:
            it.SetLocked(True); b.Add(it); items.append(it)
        print(f'bridge: joined {pair}')
    b.Save(dst)


if __name__ == '__main__':
    if sys.argv[1] == '--bridge':
        bridge(sys.argv[2], sys.argv[3], sys.argv[4:])
    else:
        main(sys.argv[1], sys.argv[2], sys.argv[3:])
