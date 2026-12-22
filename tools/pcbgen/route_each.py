#!/usr/bin/env python3
"""Run astar.py one connection at a time with a time limit, keeping each success.

Usage: python3 route_each.py <board.kicad_pcb> <seconds> CONN [CONN ...]   (board edited in place)
"""
import os, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
board, limit, conns = sys.argv[1], float(sys.argv[2]), sys.argv[3:]
tmp = os.path.splitext(board)[0] + '.each.kicad_pcb'
ok = bad = 0
for c in conns:
    shutil.copy(board, tmp)
    try:
        r = subprocess.run([sys.executable, os.path.join(HERE, 'astar.py'), tmp, tmp, c],
                           capture_output=True, text=True, timeout=limit)
        out = r.stdout.strip().splitlines()[-1:] if r.stdout.strip() else ['(no output)']
        if r.returncode == 0 and 'routed' in out[0]:
            shutil.copy(tmp, board); ok += 1
        else:
            bad += 1
        print(out[0], flush=True)
    except subprocess.TimeoutExpired:
        bad += 1
        print(f'timeout: {c}', flush=True)
print(f'route_each: {ok} routed, {bad} failed')
