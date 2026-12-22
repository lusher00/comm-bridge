#!/usr/bin/env python3
"""Move or rotate placed parts on a routed board and drop the copper that served their pads.

Every track and via that touches a moved part's pads is removed (dangling.py and close.py
deal with the rest). Holes can also get a smaller courtyard circle.

Usage: python3 nudge.py <in.kicad_pcb> <out.kicad_pcb>   (edits are in MOVES / HOLE_COURTYARD)
"""
import os, sys
import pcbnew

MM = pcbnew.FromMM


def kxy(x, y):
    return pcbnew.VECTOR2I(MM(x + 50), MM(150 - y))


MOVES = {
    # CAN activity LEDs: 0603s stood on end, 1.6 mm pitch, so the courtyards clear
    'D601': (2.4, 75.0, 90), 'D602': (4.0, 75.0, 90), 'R606': (7.0, 75.0, 90), 'R607': (8.6, 75.0, 90),
    # LED + resistor pairs, also on end
    'R207': (43.6, 70.0, 90), 'D203': (45.2, 70.0, 270),
    'R509': (85.3, 37.0, 90), 'D504': (83.7, 37.0, 270),
    'R306': (49.3, 67.5, 90), 'D301': (47.7, 67.5, 270),
    # strain-relief holes clear of the connector courtyards
    'H9': (21.0, 14.8, 0), 'H10': (51.5, 14.8, 0), 'H11': (89.3, 7.8, 0), 'H12': (97.3, 39.3, 0),
}
HOLE_COURTYARD = {'H9': 2.0, 'H10': 2.0, 'H11': 2.0, 'H12': 2.0}   # radius, mm (tie-wrap room)


ROWS = {
    # RS-485 and RS-232 activity LED rows, between J604 and J603 where their bus lines can reach.
    # LEDs at the right (towards the Qwiic edge), 0603s stood on end at 1.6 mm pitch.
    48.4: ('C604', 'U602', 'R608', 'R609', 'D603', 'D604'),
    51.8: ('C605', 'U603', 'R610', 'R611', 'D605', 'D606'),
}
ROW_X = (81.5, 83.7, 86.3, 87.9, 89.9, 91.5)
ROW_ROT = (90, 0, 90, 90, 270, 270)


FIX2 = {
    'R509': (85.3, 38.0, 90), 'D504': (83.7, 38.0, 270),
    'TP502': (25.25, 14.0, 0), 'TP504': (63.4, 35.3, 0), 'H11': (89.3, 8.3, 0),
}


def main(src, dst):
    if '--fix2' in sys.argv:
        MOVES.clear(); MOVES.update(FIX2)
    if '--rows' in sys.argv:
        MOVES.clear()
        for y, refs in ROWS.items():
            for ref, x, rot in zip(refs, ROW_X, ROW_ROT):
                MOVES[ref] = (x, y, rot)
    b = pcbnew.LoadBoard(src)
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    moved = []
    for ref, (x, y, rot) in MOVES.items():
        if ref not in fps:
            continue
        f = fps[ref]
        f.SetPosition(kxy(x, y))
        f.SetOrientation(pcbnew.EDA_ANGLE(rot, pcbnew.DEGREES_T))
        moved.append(f)
    for ref, r in HOLE_COURTYARD.items():
        if ref not in fps:
            continue
        for g in fps[ref].GraphicalItems():
            if g.GetClass() in ('FP_SHAPE', 'MGRAPHIC') and g.GetLayer() in (pcbnew.F_CrtYd, pcbnew.B_CrtYd) \
                    and g.GetShape() == pcbnew.SHAPE_T_CIRCLE:
                c = g.GetStart0()
                g.SetEnd0(pcbnew.VECTOR2I(c.x + MM(r), c.y))
                g.SetDrawCoord()
    kill = []
    for t in b.GetTracks():
        for f in moved:
            hit = False
            for p in f.Pads():
                for L in (pcbnew.F_Cu, pcbnew.B_Cu):
                    if t.IsOnLayer(L) and p.IsOnLayer(L) and \
                            t.GetEffectiveShape(L).Collide(p.GetEffectiveShape(L), MM(0.2)):
                        hit = True
                if p.HasHole() and t.GetEffectiveShape(pcbnew.F_Cu if t.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu) \
                        .Collide(p.GetEffectiveHoleShape(), MM(0.4)):
                    hit = True
            if hit:
                kill.append(t)
                break
    if '--rows' in sys.argv:
        for y in ROWS:
            r = pcbnew.SHAPE_RECT(kxy(ROW_X[0] - 1.2, y + 1.7), MM(ROW_X[-1] - ROW_X[0] + 2.4), MM(3.4))
            for t in b.GetTracks():
                if t in kill or t.IsLocked() and False:
                    continue
                if any(t.IsOnLayer(L) and t.GetEffectiveShape(L).Collide(r, 0) for L in (pcbnew.F_Cu,)):
                    kill.append(t)
    for t in kill:
        b.Remove(t)
    b.Save(dst)
    print(f'nudge: {len(moved)} parts moved, {len(kill)} tracks and vias removed')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
    sys.stdout.flush()
    os._exit(0)
