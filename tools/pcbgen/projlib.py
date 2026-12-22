#!/usr/bin/env python3
"""Copy every footprint used on the board into project-local libraries.

KiCad 10 DRC compares each board footprint with its library copy (lib_footprint_mismatch).
The board was built from the KiCad 7 libraries and then trimmed (silk clear of edges and pads,
thermal vias, pad overrides), so it can never match the stock KiCad 10 copies. This writes
hardware/lib/<nickname>.pretty with the footprints exactly as placed, and a project
fp-lib-table that maps the same nicknames to them. Project rows shadow global rows of the
same nickname in KiCad 10, so the schematic's footprint fields stay valid.

All instances of one footprint must be identical. Where silk trimming made them differ,
the instances are reconciled by keeping only the strokes every instance still has.

Usage: python3 projlib.py <board.kicad_pcb> <hardware dir>
(board edited in place when reconciling)
"""
import os, sys
import pcbnew

T = pcbnew.ToMM


def _norm(f, pts, layer):
    """Footprint-local coordinates as on the top side (bottom instances are mirrored in y)."""
    if f.IsFlipped():
        return [(p[0], -p[1]) for p in pts], pcbnew.FlipLayer(layer)
    return pts, layer


def shape_key(f, g):
    pts = [g.GetStart0(), g.GetEnd0()]
    extra = ()
    st = g.GetShape()
    if st == pcbnew.SHAPE_T_ARC:
        pts.append(g.GetArcMid0() if hasattr(g, 'GetArcMid0') else g.GetCenter0())
    if st == pcbnew.SHAPE_T_POLY:
        ps = g.GetPolyShape()
        extra = tuple((p.x, p.y) for p in [ps.CVertex(i) for i in range(ps.TotalVertices())])
    pts, layer = _norm(f, [(p.x, p.y) for p in pts] + list(extra), g.GetLayer())
    return (layer, int(st), tuple(pts), g.GetWidth())


def pad_key(f, p):
    lset = pcbnew.FlipLayerMask(p.GetLayerSet()) if f.IsFlipped() else p.GetLayerSet()
    pos, _ = _norm(f, [(p.GetPos0().x, p.GetPos0().y)], 0)
    return (p.GetNumber(), pos[0], int(p.GetShape()), (p.GetSize().x, p.GetSize().y),
            (p.GetDrillSize().x, p.GetDrillSize().y), int(p.GetAttribute()), lset.FmtHex(),
            int(p.GetZoneConnection()), p.GetLocalClearance(), round(p.GetOrientation().AsDegrees()
            - f.GetOrientation().AsDegrees(), 3) % 360)


def silk_shapes(f):
    return [g for g in f.GraphicalItems() if g.GetClass() in ('FP_SHAPE', 'MGRAPHIC')]


def main(board_path, hw):
    b = pcbnew.LoadBoard(board_path)
    groups = {}
    for f in b.GetFootprints():
        fid = f.GetFPID()
        groups.setdefault((str(fid.GetLibNickname()), str(fid.GetLibItemName())), []).append(f)

    removed = 0
    bad = []
    keep = []
    for key, fps in sorted(groups.items()):
        pads = {tuple(sorted(pad_key(f, p) for p in f.Pads())) for f in fps}
        if len(pads) > 1:
            bad.append((key, [f.GetReference() for f in fps]))
        common = None
        for f in fps:
            ks = {shape_key(f, g) for g in silk_shapes(f)}
            common = ks if common is None else common & ks
        for f in fps:
            for g in silk_shapes(f):
                if shape_key(f, g) not in common:
                    f.Remove(g)
                    keep.append(g)
                    removed += 1
    if bad:
        for key, refs in bad:
            print(f'pads differ between instances of {key[0]}:{key[1]}: {" ".join(refs)}')
        sys.exit(1)
    b.Save(board_path)

    libdir = os.path.join(hw, 'lib')
    os.makedirs(libdir, exist_ok=True)
    nicks = sorted({k[0] for k in groups})
    for n in nicks:
        path = os.path.join(libdir, n + '.pretty')
        os.makedirs(path, exist_ok=True)
        for fn in os.listdir(path):
            if fn.endswith('.kicad_mod'):
                os.remove(os.path.join(path, fn))
    for (nick, name), fps in sorted(groups.items()):
        f = fps[0].Duplicate()
        keep.append(f)
        if f.IsFlipped():
            f.Flip(f.GetPosition(), False)
        f.SetOrientation(pcbnew.EDA_ANGLE(0, pcbnew.DEGREES_T))
        f.SetPosition(pcbnew.VECTOR2I(0, 0))
        f.SetReference('REF**')
        f.Reference().SetVisible(True)
        f.SetValue(name)
        for p in f.Pads():
            p.SetNetCode(0)
        f.SetAttributes(f.GetAttributes() & ~(pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES
                                              | getattr(pcbnew, 'FP_DNP', 0)))
        pcbnew.FootprintSave(os.path.join(libdir, nick + '.pretty'), f)

    rows = '\n'.join(
        f'  (lib (name "{n}")(type "KiCad")(uri "${{KIPRJMOD}}/lib/{n}.pretty")(options "")'
        f'(descr "Footprints exactly as placed on comm-bridge rev A"))' for n in nicks)
    open(os.path.join(hw, 'fp-lib-table'), 'w').write(f'(fp_lib_table\n  (version 7)\n{rows}\n)\n')
    print(f'projlib: {len(groups)} footprints in {len(nicks)} libraries, {removed} silk strokes reconciled')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
    sys.stdout.flush()
    os._exit(0)
