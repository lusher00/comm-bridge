#!/usr/bin/env python3
"""Close the connections the autorouter left open, using astar.py and patch_planes.py.

Usage: python3 close.py <in.kicad_pcb> <out.kicad_pcb> [rounds]
(the .kicad_pro next to <in> must carry the net classes; it is copied next to <out>)

Each round runs DRC, reads the unconnected pairs, and routes each one with the fine-grid A*
(pad to pad, pad to a point on a track, or point to point). Plane-net pads stranded in a
pour island get a via to their plane. Stops when nothing is open or a round fixes nothing.
"""
import os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import finish_loop
import plan

ITEM = re.compile(r'@\(([-\d.]+) mm, ([-\d.]+) mm\): (.*)')
PAD = re.compile(r'[Pp]ad (\S+) \[([^\]]*)\] of (\S+)')
NET = re.compile(r'\[([^\]]*)\]')


def pairs(rpt):
    txt = open(rpt).read()
    sec = txt[txt.index('unconnected pads'):] if 'unconnected pads' in txt else txt
    blocks = sec.split('[unconnected_items]')[1:]
    out = []
    for blk in blocks:
        items = ITEM.findall(blk)[:2]
        if len(items) < 2:
            continue
        ends = []
        for x, y, desc in items:
            m = PAD.search(desc)
            if m:
                ends.append(('pad', f'{m.group(3)}.{m.group(1)}', m.group(2)))
            elif desc.startswith('Zone'):
                ends.append(('zone', None, None))
            else:
                m = NET.search(desc)
                ends.append(('pt', f'@{float(x) - 50:.4f},{150 - float(y):.4f}', m.group(1) if m else None))
        out.append(ends)
    return out


def main(src, dst, rounds=3):
    pro = os.path.splitext(src)[0] + '.kicad_pro'
    cur = os.path.splitext(dst)[0] + '.work.kicad_pcb'
    shutil.copy(src, cur)
    shutil.copy(pro, os.path.splitext(cur)[0] + '.kicad_pro')
    shutil.copy(pro, os.path.splitext(dst)[0] + '.kicad_pro')
    rpt = os.path.splitext(dst)[0] + '.close.rpt'
    last = None
    for r in range(rounds):
        n = finish_loop.drc(cur, rpt)
        print(f'close: round {r}: {n} unconnected')
        if n == 0 or (last is not None and n >= last):
            break
        last = n
        conns, zones = [], False
        for ends in pairs(rpt):
            kinds = [e[0] for e in ends]
            if 'zone' in kinds:
                zones = True
                continue
            ends.sort(key=lambda e: e[0] != 'pad')
            a, b = ends
            if a[2] in plan.FANOUT:
                # plane net: drop a via into the plane instead of a long trace to the other piece
                conns += [f'{e[1]}:@plane:0.25' for e in ends]
                continue
            width = ':0.25' if (a[2] or '').startswith(('+', 'GND', 'VISO', 'ISO_GND', 'VBUS')) else ''
            conns.append(f'{a[1]}:{b[1]}{width}')
        if zones:
            r_ = subprocess.run([sys.executable, os.path.join(HERE, 'patch_planes.py'), cur, cur], check=True,
                                capture_output=True, text=True)
            print(r_.stdout.strip())
            for line in r_.stdout.splitlines():
                m = re.match(r'patch: no via spot for (\S+) ', line)
                if m:
                    conns.append(f'{m.group(1)}:@plane:0.25')
        if conns:
            # one connection per process with a time limit, so one hopeless search can't stall the rest
            seen = []
            for c in conns:
                if c not in seen:
                    seen.append(c)
            subprocess.run([sys.executable, os.path.join(HERE, 'route_each.py'), cur, '60'] + seen, check=True)
    shutil.copy(cur, dst)
    print(f'close: {finish_loop.drc(dst, rpt)} unconnected in {dst}')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 3)
