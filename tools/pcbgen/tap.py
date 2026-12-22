#!/usr/bin/env python3
"""Connect a pad to the nearest reachable copper of its own net.

Tries the net's track points (ends and midpoints) nearest the pad first, each in its own
astar.py run with a time limit, and keeps the first that routes.

Usage: python3 tap.py <board.kicad_pcb> <seconds> REF.PAD [REF.PAD ...]   (board edited in place)
"""
import math, os, shutil, subprocess, sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
T = pcbnew.ToMM
TRIES = 6


def targets(board, pad_id):
    b = pcbnew.LoadBoard(board)
    ref, num = pad_id.split('.')
    f = [x for x in b.GetFootprints() if x.GetReference() == ref][0]
    p = [q for q in f.Pads() if q.GetNumber() == num][0]
    net = p.GetNetname()
    px, py = T(p.GetPosition().x) - 50, 150 - T(p.GetPosition().y)
    # copper already joined to this pad is not a target
    own = set()
    pts = []
    for t in b.GetTracks():
        if t.GetNetname() != net or t.GetClass() == 'PCB_VIA':
            continue
        if t.IsOnLayer(pcbnew.F_Cu) and t.GetEffectiveShape(pcbnew.F_Cu).Collide(p.GetEffectiveShape(pcbnew.F_Cu), 0):
            continue
        s, e = t.GetStart(), t.GetEnd()
        near = pcbnew.SEG(s, e).NearestPoint(p.GetPosition())
        for v in (near, s, e):
            x, y = T(v.x) - 50, 150 - T(v.y)
            pts.append((math.hypot(x - px, y - py), x, y))
    pts.sort()
    out, last = [], None
    for d, x, y in pts:
        if last and math.hypot(x - last[0], y - last[1]) < 2.0:
            continue
        out.append((x, y)); last = (x, y)
        if len(out) >= TRIES:
            break
    return out


def main(board, limit, pads):
    tmp = os.path.splitext(board)[0] + '.tap.kicad_pcb'
    for pad in pads:
        done = False
        for x, y in targets(board, pad):
            shutil.copy(board, tmp)
            conn = f'{pad}:@{x:.4f},{y:.4f}'
            try:
                r = subprocess.run([sys.executable, os.path.join(HERE, 'astar.py'), tmp, tmp, conn],
                                   capture_output=True, text=True, timeout=limit)
            except subprocess.TimeoutExpired:
                print(f'  timeout {conn}', flush=True)
                continue
            if 'routed' in r.stdout:
                shutil.copy(tmp, board)
                print(r.stdout.strip().splitlines()[-1], flush=True)
                done = True
                break
            print(f'  no path {conn}', flush=True)
        if not done:
            print(f'tap: FAILED {pad}', flush=True)


if __name__ == '__main__':
    main(sys.argv[1], float(sys.argv[2]), sys.argv[3:])
