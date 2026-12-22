#!/usr/bin/env python3
"""Fast geometric removal of dead-end copper (no DRC per item).

A track end is dead when no other copper of its net touches it on that layer: no track,
via, pad or zone fill. Such tracks are removed, and so are vias that touch no track, pad
or plane of their net, until nothing changes. Zones must be filled (run after DRC/fill).

Usage: python3 prune.py <in.kicad_pcb> <out.kicad_pcb>
"""
import gc, os, sys
import pcbnew

gc.disable()   # removed board items must never be freed by Python
KEEP = []

MM = pcbnew.FromMM
CU = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)


def main(src, dst):
    b = pcbnew.LoadBoard(src)
    pads = {}
    for f in b.GetFootprints():
        for p in f.Pads():
            pads.setdefault(p.GetNetCode(), []).append(p)
    fills = {}
    for z in b.Zones():
        if z.GetIsRuleArea():
            continue
        for L in CU:
            if z.IsOnLayer(L):
                fills.setdefault((z.GetNetCode(), L), []).append(z.GetFilledPolysList(L))
    items = {}
    for t in b.GetTracks():
        items.setdefault(t.GetNetCode(), []).append(t)
    removed = 0
    while True:
        dead = []
        for net, its in items.items():
            if net == 0:
                continue
            for t in its:
                if t.GetClass() == 'PCB_VIA':
                    pos = t.GetPosition()
                    touch = any(o is not t and o.GetClass() != 'PCB_VIA' and
                                pcbnew.SEG(o.GetStart(), o.GetEnd()).Distance(pos) <= o.GetWidth() // 2 + t.GetWidth() // 2
                                for o in its)
                    touch = touch or any(p.HitTest(pos) for p in pads.get(net, []))
                    touch = touch or any(f.Collide(pos, 0) for L in CU for f in fills.get((net, L), []))
                    if not touch:
                        dead.append(t)
                    continue
                L = t.GetLayer()
                for e in (t.GetStart(), t.GetEnd()):
                    ok = False
                    for o in its:
                        if o is t:
                            continue
                        if o.GetClass() == 'PCB_VIA':
                            if (o.GetPosition() - e).EuclideanNorm() <= o.GetWidth() // 2:
                                ok = True; break
                        elif o.GetLayer() == L and pcbnew.SEG(o.GetStart(), o.GetEnd()).Distance(e) <= o.GetWidth() // 2:
                            ok = True; break
                    if not ok:
                        ok = any(p.IsOnLayer(L) and p.GetEffectiveShape(L).Collide(pcbnew.SHAPE_CIRCLE(e, 1), 0)
                                 for p in pads.get(net, []))
                    if not ok:
                        ok = any(f.Collide(e, 0) for f in fills.get((net, L), []))
                    if not ok:
                        dead.append(t)
                        break
        if not dead:
            break
        for t in dead:
            items[t.GetNetCode()].remove(t)
            b.Remove(t)
            KEEP.append(t)
        removed += len(dead)
    b.Save(dst)
    print(f'prune: {removed} dead tracks and vias removed')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
    sys.stdout.flush()
    os._exit(0)
