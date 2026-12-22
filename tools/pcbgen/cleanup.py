#!/usr/bin/env python3
"""Remove vias that connect on one layer only, and sliver tracks with a dead end, as DRC reports them.

Usage: python3 cleanup.py <in.kicad_pcb> <out.kicad_pcb>
One round per run (vias, then dead-end tracks); run it again until it removes nothing.
A round that would open a connection is undone.
"""
import math, os, re, shutil, sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import finish_loop

ITEM = re.compile(r'@\(([-\d.]+) mm, ([-\d.]+) mm\): (Via|Track) \[([^\]]*)\]')


def main(src, dst):
    shutil.copy(src, dst)
    pro = os.path.splitext(src)[0] + '.kicad_pro'
    shutil.copy(pro, os.path.splitext(dst)[0] + '.kicad_pro')
    rpt = os.path.splitext(dst)[0] + '.cleanup.rpt'
    before = finish_loop.drc(dst, rpt)
    total = 0
    for rnd in range(8):
        txt = open(rpt).read()
        hits = []
        for blk in re.split(r'\n(?=\[)', txt):
            if blk.startswith('[via_dangling]') or blk.startswith('[track_dangling]'):
                m = ITEM.search(blk)
                if m:
                    hits.append((float(m.group(1)), float(m.group(2)), m.group(3), m.group(4)))
        if not hits:
            break
        vias_left = any(h[2] == 'Via' for h in hits)
        b = pcbnew.LoadBoard(dst)
        doomed = []
        for t in b.GetTracks():
            for x, y, kind, net in hits:
                if vias_left and kind != 'Via':
                    continue        # vias first; their stubs show up as dead ends next round
                if t.GetNetname() != net:
                    continue
                if kind == 'Via' and t.GetClass() == 'PCB_VIA':
                    p = t.GetPosition()
                    if math.hypot(pcbnew.ToMM(p.x) - x, pcbnew.ToMM(p.y) - y) < 0.005:
                        doomed.append(t); break
                if kind == 'Track' and t.GetClass() == 'PCB_TRACK':
                    if t.HitTest(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)), 1000):
                        doomed.append(t); break
        if not doomed:
            break
        for t in doomed:
            b.Remove(t)
        shutil.copy(dst, dst + '.bak')
        b.Save(dst)
        del b
        after = finish_loop.drc(dst, rpt)
        if after > before:
            # a reported dead end was still a link somewhere: undo this round and keep the rest
            shutil.copy(dst + '.bak', dst)
            finish_loop.drc(dst, rpt)
            break
        total += len(doomed)
        break               # one round per process (KiCad 7 SWIG breaks on the next LoadBoard); run again
    print(f'cleanup: removed {total} dead vias and tracks, {finish_loop.drc(dst, rpt)} unconnected')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
