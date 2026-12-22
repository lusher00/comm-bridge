#!/usr/bin/env python3
"""Run DRC and finish.py in turns until nothing is left open or nothing improves.

Usage: python3 finish_loop.py <in.kicad_pcb> <out.kicad_pcb> [rounds]
(the .kicad_pro next to <in> must carry the net classes)
"""
import os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DRC = ('import pcbnew,sys; b=pcbnew.LoadBoard(sys.argv[1]); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(sys.argv[1]); '
       'pcbnew.WriteDRCReport(b, sys.argv[2], pcbnew.EDA_UNITS_MILLIMETRES, True)')


def drc(board, rpt):
    subprocess.run([sys.executable, '-c', DRC, board, rpt], check=True, stderr=subprocess.DEVNULL)
    txt = open(rpt).read()
    m = re.search(r'Found (\d+) unconnected', txt)
    return int(m.group(1)) if m else -1


def main(src, dst, rounds=8):
    work = os.path.splitext(dst)[0]
    cur = work + '.r0.kicad_pcb'
    shutil.copy(src, cur)
    pro = os.path.splitext(src)[0] + '.kicad_pro'
    best = None
    for r in range(int(rounds)):
        shutil.copy(pro, os.path.splitext(cur)[0] + '.kicad_pro')
        rpt = work + f'.r{r}.rpt'
        n = drc(cur, rpt)
        print(f'round {r}: {n} unconnected', flush=True)
        if best is None or n < best[0]:
            best = (n, cur)
        if n == 0:
            break
        nxt = work + f'.r{r + 1}.kicad_pcb'
        out = subprocess.run([sys.executable, os.path.join(HERE, 'finish.py'), cur, rpt, nxt], capture_output=True, text=True)
        print('  ' + ' '.join(l for l in out.stdout.splitlines() if l.startswith('finish')), flush=True)
        if out.returncode:
            print(out.stderr[-2000:]); break
        cur = nxt
    shutil.copy(best[1], dst)
    shutil.copy(pro, os.path.splitext(dst)[0] + '.kicad_pro')
    print(f'best: {best[0]} unconnected -> {dst}')


if __name__ == '__main__':
    main(*sys.argv[1:])
