#!/usr/bin/env python3
"""Remove every track and via KiCad's DRC reports as dangling, a whole round at a time.

Faster than dangling.py (one DRC per round, not per item). Repeats until a DRC reports
none, or 8 rounds.  Usage: python3 dangle_batch.py <board.kicad_pcb> (edited in place)
"""
import os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import finish_loop

CODE = r'''
import gc, os, re, sys, pcbnew
gc.disable()
board, rpt = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(board)
T = pcbnew.ToMM
want = []
txt = open(rpt).read()
for kind, body in re.findall(r'^\[(track_dangling|via_dangling)\]:.*?\n((?:    .*\n)+)', txt, re.M):
    m = re.search(r'@\(([-\d.]+) mm, ([-\d.]+) mm\): (Track|Via) \[([^\]]*)\]', body)
    if m:
        want.append((float(m.group(1)), float(m.group(2)), m.group(3), m.group(4)))
kill = []
for t in b.GetTracks():
    isvia = t.GetClass() == 'PCB_VIA'
    for x, y, kind, net in want:
        if (kind == 'Via') != isvia or t.GetNetname() != net:
            continue
        p = pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))
        if isvia:
            hit = t.GetPosition().Distance(p) < 1000 if hasattr(t.GetPosition(), 'Distance') else (abs(t.GetPosition().x - p.x) < 1000 and abs(t.GetPosition().y - p.y) < 1000)
        else:
            hit = min((t.GetStart() - p).EuclideanNorm(), (t.GetEnd() - p).EuclideanNorm()) < 1000
        if hit and not t.IsLocked() or hit:
            kill.append(t); break
for t in kill:
    b.Remove(t)
print(len(kill))
b.Save(board)
os._exit(0)
'''

board = sys.argv[1]
rpt = board.replace('.kicad_pcb', '.dang.rpt')
for rnd in range(8):
    finish_loop.drc(board, rpt)
    n = len(re.findall(r'^\[(?:track|via)_dangling\]', open(rpt).read(), re.M))
    if not n:
        print(f'dangle_batch: clean after {rnd} rounds'); break
    out = subprocess.run([sys.executable, '-c', CODE, board, rpt], capture_output=True, text=True).stdout.strip()
    print(f'dangle_batch: round {rnd + 1}: {n} reported, {out} removed')
