#!/usr/bin/env python3
"""Prepare a routed board for a local Freerouting repair pass.

Usage: python3 incr.py <in.kicad_pcb> <out.kicad_pcb> x,y,r [x,y,r ...]

Locks every track and via except those within the given circles (board mm, y up), so the
autorouter may only rip up and re-route copper there. The original lock state is saved in
<out>.locks; route.py --repair drops the unlocked copper before importing the session and
restores the original lock state afterwards.
"""
import json, math, sys
import pcbnew


def bxy(p):
    return (pcbnew.ToMM(p.x) - 50, 150 - pcbnew.ToMM(p.y))


def key(t):
    if t.GetClass() == 'PCB_VIA':
        return ['v', t.GetPosition().x, t.GetPosition().y]
    return ['t', t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y, t.GetLayer()]


def main(src, dst, circles):
    b = pcbnew.LoadBoard(src)
    circles = [tuple(map(float, c.split(','))) for c in circles]
    orig = [key(t) for t in b.GetTracks() if t.IsLocked()]
    free = 0
    for t in b.GetTracks():
        pts = [bxy(t.GetPosition())] if t.GetClass() == 'PCB_VIA' else [bxy(t.GetStart()), bxy(t.GetEnd())]
        inside = (not t.IsLocked()) and any(math.dist(p, (x, y)) < r for p in pts for x, y, r in circles)
        t.SetLocked(not inside)
        free += inside
    b.Save(dst)
    json.dump(orig, open(dst + '.locks', 'w'))
    print(f'incr: {free} tracks/vias free to move')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
