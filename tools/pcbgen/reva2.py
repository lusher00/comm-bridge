#!/usr/bin/env python3
"""Rev A second pass: place the parts added or moved after the first full route, then clear room.

Every op is in board coordinates (mm, origin bottom-left, y up), as in plan.py.
After placing, any copper of another net that now overlaps a moved part (pads plus clearance)
is removed, so close.py can route around it.

Usage: python3 reva2.py <in.kicad_pcb> <out.kicad_pcb>
"""
import os, sys
import pcbnew

MM = pcbnew.FromMM


def kxy(x, y):
    return pcbnew.VECTOR2I(MM(x + 50), MM(150 - y))


# ref: (x, y, rotation)
PLACE = {
    'R115': (23.2, 52.0, 90),      # 5 V buck output link, 2512, pad 1 in the buck island
    'R116': (21.7, 60.0, 0),       # 3.3 V buck output link
    # second status LED (GPIO48)
    'R207': (43.0, 70.0, 0),
    'D203': (45.2, 70.0, 180),
    # test loops: >= 8 mm apart for two alligator clips, GND loop 8-15 mm from each rail loop
    'TP502': (25.25, 13.75, 0),
    'TP504': (62.9, 34.75, 0),
    'TP602': (68.65, 40.5, 0),
    'TP104': (2.7, 48.45, 0),
    'TP107': (11.625, 65.25, 0),
    # rail LEDs: VISO on the isolated side, +3V3_LORA next to R305
    'R509': (85.6, 37.0, 180), 'D504': (83.4, 37.0, 0),
    'R306': (49.6, 67.5, 180), 'D301': (47.4, 67.5, 0),
    # TX/RX activity LEDs, one row per bus (TX green, RX yellow), LEDs nearest the board edge
    'D601': (2.8, 75.0, 0), 'D602': (5.6, 75.0, 0), 'R606': (8.6, 75.0, 0), 'R607': (11.4, 75.0, 0), 'U601': (14.8, 75.0, 0), 'C603': (17.6, 75.0, 90),   # CAN
    'D603': (2.8, 72.2, 0), 'D604': (5.6, 72.2, 0), 'R608': (8.6, 72.2, 0), 'R609': (11.4, 72.2, 0), 'U602': (14.8, 72.2, 0), 'C604': (17.6, 72.2, 90),   # RS-485
    'D605': (2.8, 69.4, 0), 'D606': (5.6, 69.4, 0), 'R610': (8.6, 69.4, 0), 'R611': (11.4, 69.4, 0), 'U603': (14.8, 69.4, 0), 'C605': (17.6, 69.4, 90),   # RS-232
}

# strain-relief holes (MEC7-MEC11): 3.0 mm unplated, within 15 mm of a wire entry
HOLES = {
    'H9': (21.0, 14.5),     # J101 / J501
    'H10': (51.5, 14.5),    # J501 / J502
    'H11': (88.85, 7.8),    # J504
    'H12': (97.3, 38.7),    # J503
}

# (layer, net, priority, polygon) local copper islands for the buck outputs
ZONES = [
    ('F.Cu', 'Net-(C105-Pad1)', 6, [(18.6, 37.3), (25.4, 37.3), (25.4, 49.2), (18.6, 49.2)]),
    ('F.Cu', 'Net-(C111-Pad1)', 6, [(14.4, 52.15), (18.75, 52.15), (18.75, 56.7), (14.4, 56.7)]),
]

CLEAR = 0.2
# parts swapped in place (new footprint) whose pads may now sit on other copper
RECHECK = ['R504', 'R505']


def main(src, dst):
    b = pcbnew.LoadBoard(src)
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    moved = []
    for ref, (x, y, rot) in PLACE.items():
        f = fps[ref]
        f.SetPosition(kxy(x, y))
        f.SetOrientation(pcbnew.EDA_ANGLE(rot, pcbnew.DEGREES_T))
        moved.append(f)
    moved += [fps[r] for r in RECHECK]
    for ref, (x, y) in HOLES.items():
        if ref in fps:
            f = fps[ref]
        else:
            f = pcbnew.FootprintLoad('/usr/share/kicad/footprints/MountingHole.pretty', 'MountingHole_3mm')
            f.SetFPID(pcbnew.LIB_ID('MountingHole', 'MountingHole_3mm'))
            f.SetReference(ref)
            f.SetValue('strain relief')
            f.SetAttributes(f.GetAttributes() | pcbnew.FP_BOARD_ONLY | pcbnew.FP_EXCLUDE_FROM_BOM
                            | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
            b.Add(f)
            fps[ref] = f
        f.SetPosition(kxy(x, y))
        moved.append(f)
    for layer, net, prio, poly in ZONES:
        z = pcbnew.ZONE(b)
        z.SetLayer(b.GetLayerID(layer))
        z.SetNetCode(b.FindNet(net).GetNetCode())
        o = z.Outline(); o.NewOutline()
        for x, y in poly:
            v = kxy(x, y); o.Append(v.x, v.y)
        z.SetAssignedPriority(prio)
        z.SetLocalClearance(MM(0.3))
        z.SetMinThickness(MM(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        z.SetZoneName(net + ' buck island')
        b.Add(z)
    zone_shapes = []
    for layer, net, prio, poly in ZONES:
        s = pcbnew.SHAPE_LINE_CHAIN()
        for x, y in poly:
            v = kxy(x, y); s.Append(v.x, v.y)
        s.SetClosed(True)
        zone_shapes.append((b.GetLayerID(layer), net, pcbnew.SHAPE_SIMPLE(s)))
    kill = []
    for t in b.GetTracks():
        hit = False
        for f in moved:
            for p in f.Pads():
                if p.GetNetCode() == t.GetNetCode():
                    continue
                for L in (pcbnew.F_Cu, pcbnew.B_Cu):
                    if t.IsOnLayer(L) and p.IsOnLayer(L) and \
                            t.GetEffectiveShape(L).Collide(p.GetEffectiveShape(L), MM(CLEAR)):
                        hit = True
                if p.HasHole() and t.GetEffectiveShape(pcbnew.F_Cu if t.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu) \
                        .Collide(p.GetEffectiveHoleShape(), MM(0.4)):
                    hit = True
        for L, net, shp in zone_shapes:
            if t.GetNetname() != net and t.IsOnLayer(L) and t.GetEffectiveShape(L).Collide(shp, MM(0.3)):
                hit = True
        if hit and not t.IsLocked():
            kill.append(t)
        elif hit:
            print(f'  locked {t.GetClass()} {t.GetNetname()} in the way, left in place')
    for t in kill:
        b.Remove(t)
    b.Save(dst)
    print(f'reva2: {len(PLACE)} parts placed, {len(HOLES)} holes, {len(ZONES)} islands, {len(kill)} tracks and vias cleared')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
    sys.stdout.flush()
    os._exit(0)
