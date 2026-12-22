#!/usr/bin/env python3
"""Tidy the silkscreen so DRC has no silk warnings.

Usage: python3 silk.py <in.kicad_pcb> <out.kicad_pcb>

1. Places every reference designator where it touches no pad, no other silk and stays clear of
   the board edge: on the part body if it fits, else around the courtyard. A reference with no
   free spot is hidden on silk (it stays on the Fab layer for assembly drawings).
2. Runs DRC and deletes footprint silk graphics it still flags (outline strokes running over
   another part's pads or past the board edge), then hides any reference still flagged.
"""
import os, re, shutil, sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import finish_loop

MM = pcbnew.FromMM
CL_PAD, CL_SILK, CL_EDGE = 0.15, 0.15, 0.35
SILK = {pcbnew.F_SilkS: (pcbnew.F_Cu, pcbnew.F_Mask), pcbnew.B_SilkS: (pcbnew.B_Cu, pcbnew.B_Mask)}


def place_refs(b):
    edge = pcbnew.SHAPE_POLY_SET()
    b.GetBoardPolygonOutlines(edge)
    bb_board = b.GetBoardEdgesBoundingBox()
    fps = sorted(b.GetFootprints(), key=lambda f: -f.GetBoundingBox(False, False).GetArea())
    pads = {l: [p for f in b.GetFootprints() for p in f.Pads() if p.IsOnLayer(cu)] for l, (cu, _) in SILK.items()}
    graphics = {l: [g for f in b.GetFootprints() for g in f.GraphicalItems()
                    if g.GetLayer() == l and g.GetClass() != 'MTEXT' and g.GetClass() != 'FP_TEXT']
                + [d for d in b.GetDrawings() if d.GetLayer() == l] for l in SILK}
    placed = {l: [] for l in SILK}
    hidden = moved = 0

    def fits(t, l):
        s = t.GetEffectiveShape(l)
        cu = SILK[l][0]
        bb = t.GetBoundingBox()
        # inside the board with margin
        for c in (bb.GetOrigin(), bb.GetEnd(), pcbnew.VECTOR2I(bb.GetLeft(), bb.GetBottom()), pcbnew.VECTOR2I(bb.GetRight(), bb.GetTop())):
            if not edge.Contains(c) or edge.Outline(0).SquaredDistance(c, True) < MM(CL_EDGE) ** 2:
                return False
        for p in pads[l]:
            if p.GetEffectiveShape(cu).Collide(s, MM(CL_PAD)):
                return False
        for g in graphics[l]:
            if g.GetEffectiveShape(l).Collide(s, MM(CL_SILK)):
                return False
        for o in placed[l]:
            if o.Collide(s, MM(CL_SILK)):
                return False
        return True

    for f in fps:
        t = f.Reference()
        l = t.GetLayer()
        if l not in SILK or not t.IsVisible():
            continue
        cy = f.GetCourtyard(pcbnew.F_CrtYd if l == pcbnew.F_SilkS else pcbnew.B_CrtYd).BBox()
        if cy.GetWidth() == 0:
            cy = f.GetBoundingBox(False, False)
        cx, cyy = cy.GetCenter().x, cy.GetCenter().y
        w2, h2 = cy.GetWidth() // 2, cy.GetHeight() // 2
        th = t.GetTextHeight()
        cands = [(cx, cyy, 0), (cx, cyy, 90)]
        for d in (0.1, 0.4, 0.8, 1.3):
            dd = MM(d) + th // 2 + MM(0.1)
            cands += [(cx, cyy - h2 - dd, 0), (cx, cyy + h2 + dd, 0), (cx - w2 - dd, cyy, 90), (cx + w2 + dd, cyy, 90),
                      (cx - w2 - dd, cyy - h2 - dd, 0), (cx + w2 + dd, cyy - h2 - dd, 0),
                      (cx - w2 - dd, cyy + h2 + dd, 0), (cx + w2 + dd, cyy + h2 + dd, 0)]
        old = (t.GetPosition(), t.GetTextAngleDegrees())
        ok = False
        for x, y, ang in cands:
            t.SetPosition(pcbnew.VECTOR2I(int(x), int(y)))
            t.SetTextAngle(pcbnew.EDA_ANGLE(ang, pcbnew.DEGREES_T))
            t.SetKeepUpright(True)
            if fits(t, l):
                ok = True
                break
        if ok:
            moved += 1
            placed[l].append(t.GetEffectiveShape(l))
        else:
            t.SetPosition(old[0]); t.SetTextAngle(pcbnew.EDA_ANGLE(old[1], pcbnew.DEGREES_T))
            t.SetVisible(False)
            hidden += 1
    return moved, hidden


ITEM = re.compile(r'@\(([-\d.]+) mm, ([-\d.]+) mm\): (.*)$', re.M)


def flagged(rpt):
    txt = open(rpt).read()
    out = []
    for blk in re.split(r'\n(?=\[)', txt):
        if blk.startswith(('[silk_overlap]', '[silk_over_copper]', '[silk_edge_clearance]')):
            out += ITEM.findall(blk)
    return out


keep = []
SHARED_PAD = {'R203', 'R204'}


def main(src, dst, clean_only=False):
    moved = hidden = 0
    if not clean_only:
        b = pcbnew.LoadBoard(src)
        moved, hidden = place_refs(b)
        b.Save(dst)
        del b
        pro = os.path.splitext(src)[0] + '.kicad_pro'
        shutil.copy(pro, os.path.splitext(dst)[0] + '.kicad_pro')
    rpt = os.path.splitext(dst)[0] + '.silk.rpt'
    finish_loop.drc(dst, rpt)
    items = flagged(rpt)
    b = pcbnew.LoadBoard(dst)
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    dele = hid = 0
    kill = []
    for x, y, desc in items:
        m = re.match(r'(.*?) of (\S+)', desc)
        kind, ref = (m.group(1), m.group(2)) if m else (desc, None)
        if 'Edge.Cuts' in desc:
            continue
        p = pcbnew.VECTOR2I(MM(float(x)), MM(float(y)))
        if ref is None or not kind.endswith('field'):
            # a stroke: find the footprint silk shape through that point
            hit = None
            for f in fps.values():
                for g in f.GraphicalItems():
                    if g.GetLayer() in SILK and g.GetClass() in ('FP_SHAPE', 'MGRAPHIC') and g.HitTest(p, MM(0.05)):
                        hit = (f, g)
                        break
                if hit:
                    break
            if hit and hit[0].GetReference() in SHARED_PAD:
                continue        # R203/R204 share a pad on purpose; the .kicad_dru waives their silk
            if hit and hit not in kill:
                kill.append(hit)
            continue
        f = fps.get(ref)
        if not f:
            continue
        if kind.startswith('Reference field'):
            if f.Reference().IsVisible():
                f.Reference().SetVisible(False); hid += 1
            continue
        if kind.startswith(('Value field', 'User text', 'Text')):
            for t in [f.Value()] + [g for g in f.GraphicalItems() if g.GetClass() == 'FP_TEXT']:
                if t.GetLayer() in SILK and t.IsVisible():
                    t.SetVisible(False)
            continue
    for f, g in kill:
        f.Remove(g)
        dele += 1
    b.Save(dst)
    keep.extend(kill)   # removed items stay owned by Python; never let GC free them twice
    finish_loop.drc(dst, rpt)
    print(f'silk: {moved} references placed, {hidden + hid} hidden, {dele} silk strokes removed, '
          f'{len(flagged(rpt))} silk items still flagged')


if __name__ == '__main__':
    # usage: silk.py SRC DST        place references, then one cleanup round
    #        silk.py --clean BOARD  one more cleanup round in place (run until 0 flagged)
    if sys.argv[1] == '--clean':
        main(sys.argv[2], sys.argv[2], clean_only=True)
    else:
        main(sys.argv[1], sys.argv[2])
    sys.stdout.flush()
    os._exit(0)
