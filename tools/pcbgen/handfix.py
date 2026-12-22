#!/usr/bin/env python3
"""Apply hand-routed tracks and vias (plan.HAND_ROUTES) to a routed board.

Usage: python3 handfix.py <in.kicad_pcb> <out.kicad_pcb>

Each entry in plan.HAND_ROUTES is one of
  ('track', layer, width, [points])   layer 'F' or 'B'; a point is (x, y) in board mm (y up)
                                      or ('pad', ref, number)
  ('via', (x, y) or ('pad', ref, number))        0.45/0.2 through via
  ('move', ref, dx, dy)               nudge a placed part (board mm, y up)
  ('remove', layer, (x, y), radius)  delete track segments of that layer that touch the circle
                                     (layer 'V': delete vias whose centre is inside it)
The net of each track or via is taken from the pad it touches, or from the nearest copper.
Run zone fill and DRC in a fresh process afterwards (KiCad 7 crashes otherwise).
"""
import math, os, sys
import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plan

MM = pcbnew.FromMM


def kxy(x, y):
    return pcbnew.VECTOR2I(MM(x + 50), MM(150 - y))


def bxy(p):
    return (pcbnew.ToMM(p.x) - 50, 150 - pcbnew.ToMM(p.y))


def main(src, dst):
    b = pcbnew.LoadBoard(src)
    fps = {f.GetReference(): f for f in b.GetFootprints()}

    def point(p):
        if isinstance(p[0], str):
            pad = fps[p[1]].FindPadByNumber(p[2])
            return bxy(pad.GetPosition()), pad.GetNetCode()
        return tuple(p), None

    def nearest_net(xy):
        best, code = 1e9, None
        for t in b.GetTracks():
            if t.GetClass() == 'PCB_VIA':
                d = math.dist(xy, bxy(t.GetPosition()))
            else:
                a, c = bxy(t.GetStart()), bxy(t.GetEnd())
                dx, dy = c[0] - a[0], c[1] - a[1]
                L = dx * dx + dy * dy
                u = 0 if L == 0 else max(0, min(1, ((xy[0] - a[0]) * dx + (xy[1] - a[1]) * dy) / L))
                d = math.dist(xy, (a[0] + u * dx, a[1] + u * dy))
            if d < best:
                best, code = d, t.GetNetCode()
        return code if best < 0.3 else None

    n_t = n_v = n_r = 0
    # removals first, collected in one pass (removing while iterating upsets KiCad 7 SWIG)
    doomed = []
    for t in b.GetTracks():
        for op in plan.HAND_ROUTES:
            if op[0] != 'remove':
                continue
            if op[1] == 'V':
                hit = t.GetClass() == 'PCB_VIA' and math.dist(bxy(t.GetPosition()), op[2]) <= op[3]
            else:
                layer = pcbnew.F_Cu if op[1] == 'F' else pcbnew.B_Cu
                hit = t.GetClass() != 'PCB_VIA' and t.GetLayer() == layer and \
                    any(math.dist(bxy(e), op[2]) <= op[3] for e in (t.GetStart(), t.GetEnd()))
            if hit:
                doomed.append(t)
                break
    for t in doomed:
        b.Remove(t)
    n_r = len(doomed)
    for op in plan.HAND_ROUTES:
        if op[0] == 'remove':
            continue
        if op[0] == 'move':
            f = fps[op[1]]
            p = f.GetPosition()
            f.SetPosition(pcbnew.VECTOR2I(p.x + MM(op[2]), p.y - MM(op[3])))
            continue
        if op[0] == 'via':
            xy, code = point(op[1])
            code = code or nearest_net(xy)
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(kxy(*xy)); v.SetWidth(MM(0.45)); v.SetDrill(MM(0.2))
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            if code is None:
                raise SystemExit(f'via at {xy}: no net found')
            v.SetNetCode(code); v.SetLocked(True); b.Add(v); n_v += 1
        elif op[0] == 'track':
            layer = pcbnew.F_Cu if op[1] == 'F' else pcbnew.B_Cu
            pts = [point(p) for p in op[3]]
            code = next((c for _, c in pts if c), None) or nearest_net(pts[0][0]) or nearest_net(pts[-1][0])
            if code is None:
                raise SystemExit(f'track {op[3]}: no net found')
            for (a, _), (c, _) in zip(pts, pts[1:]):
                t = pcbnew.PCB_TRACK(b)
                t.SetStart(kxy(*a)); t.SetEnd(kxy(*c)); t.SetWidth(MM(op[2])); t.SetLayer(layer)
                t.SetNetCode(code); t.SetLocked(True); b.Add(t); n_t += 1
    b.Save(dst)
    print(f'handfix: {n_t} segments, {n_v} vias added, {n_r} segments removed')


if __name__ == '__main__':
    main(*sys.argv[1:3])
