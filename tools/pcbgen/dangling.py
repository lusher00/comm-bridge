#!/usr/bin/env python3
"""Remove dangling track stubs and vias that DRC reports, one at a time.

Each candidate is removed in a scratch copy and DRC is run again. The removal is kept only
when the unconnected count does not rise and no new error class appears. Repeats until a
round removes nothing.

Usage: python3 dangling.py <board.kicad_pcb>   (edited in place; the .kicad_pro next to it is used)
"""
import os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import finish_loop

ITEM = re.compile(r'@\(([-\d.]+) mm, ([-\d.]+) mm\): (Track|Via) \[([^\]]*)\]')

REMOVE = r'''
import pcbnew, sys, os
MM = pcbnew.FromMM
b = pcbnew.LoadBoard(sys.argv[1])
x, y, kind, net = float(sys.argv[3]), float(sys.argv[4]), sys.argv[5], sys.argv[6]
p = pcbnew.VECTOR2I(MM(x), MM(y))
want_via = kind == 'Via'
best = None
for t in b.GetTracks():
    if t.GetNetname() != net or (t.GetClass() == 'PCB_VIA') != want_via:
        continue
    if want_via:
        d = (t.GetPosition() - p).EuclideanNorm()
    else:
        d = min((t.GetStart() - p).EuclideanNorm(), (t.GetEnd() - p).EuclideanNorm())
        if not t.HitTest(p, MM(0.01)) and d > MM(0.01):
            continue
    if d <= MM(0.02) and (best is None or d < best[0]):
        best = (d, t)
if best is None:
    print('nohit'); sys.stdout.flush(); os._exit(0)
b.Remove(best[1])
b.Save(sys.argv[2])
print('removed'); sys.stdout.flush(); os._exit(0)
'''


def counts(rpt):
    txt = open(rpt).read()
    m = re.search(r'Found (\d+) unconnected', txt)
    kinds = {}
    for k in re.findall(r'^\[([a-z_]+)\]', txt, re.M):
        kinds[k] = kinds.get(k, 0) + 1
    return (int(m.group(1)) if m else -1), kinds, txt


def dangling(txt):
    out = []
    for blk in re.split(r'\n(?=\[)', txt):
        if blk.startswith(('[track_dangling]', '[via_dangling]')):
            out += ITEM.findall(blk)
    return out


def main(board):
    base = os.path.splitext(board)[0]
    pro = base + '.kicad_pro'
    tmp = base + '.dtmp.kicad_pcb'
    rpt = base + '.dangling.rpt'
    finish_loop.drc(board, rpt)
    n0, k0, txt = counts(rpt)
    removed = 0
    while True:
        progress = False
        for x, y, kind, net in dangling(txt):
            shutil.copy(pro, os.path.splitext(tmp)[0] + '.kicad_pro')
            r = subprocess.run([sys.executable, '-c', REMOVE, board, tmp, x, y, kind, net],
                               capture_output=True, text=True)
            if 'removed' not in r.stdout:
                print(f'  {kind} {net} @({x},{y}): not found')
                continue
            trpt = base + '.dtmp.rpt'
            finish_loop.drc(tmp, trpt)
            n1, k1, txt1 = counts(trpt)
            worse = n1 > n0 or any(v > k0.get(k, 0) for k, v in k1.items())
            if worse:
                print(f'  {kind} {net} @({x},{y}): kept (removal breaks something)')
                continue
            shutil.copy(tmp, board)
            n0, k0, txt = n1, k1, txt1
            removed += 1
            progress = True
            print(f'  {kind} {net} @({x},{y}): removed')
            break          # the report changed; start over from the new one
        if not progress:
            break
    for f in (tmp, os.path.splitext(tmp)[0] + '.kicad_pro', base + '.dtmp.rpt'):
        if os.path.exists(f):
            os.remove(f)
    left = len(dangling(txt))
    print(f'dangling: {removed} removed, {left} left, {n0} unconnected')


if __name__ == '__main__':
    main(sys.argv[1])
