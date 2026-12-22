#!/usr/bin/env python3
"""Board silk text: name, revision, date, and labels for the LED block.

Usage: python3 brand.py <in.kicad_pcb> <out.kicad_pcb>
"""
import os, sys
import pcbnew

MM = pcbnew.FromMM

# (text, x, y, size mm, justify, rotation deg) in board coordinates. JLC's silk minimum is
# 1.0 mm text, so the per-LED TX/RX labels stand on end to fit the 1.6 mm LED pitch.
TEXTS = [
    ('comm-bridge rev A', 50.5, 60.6, 1.0, 'center', 0),
    ('Ryan Lush  2026-12', 39.0, 58.7, 1.0, 'center', 0),
    ('TX', 2.4, 77.6, 1.0, 'center', 90),
    ('RX', 4.0, 77.6, 1.0, 'center', 90),
    ('CAN', 19.0, 75.0, 1.0, 'left', 0),
    ('TX', 89.9, 54.1, 1.0, 'center', 90),
    ('RX', 91.5, 54.1, 1.0, 'center', 90),
    ('485', 93.0, 48.4, 1.0, 'left', 0),
    ('232', 93.0, 51.8, 1.0, 'left', 0),
]
TAG = 'brand: '


def kxy(x, y):
    return pcbnew.VECTOR2I(MM(x + 50), MM(150 - y))


def main(src, dst):
    b = pcbnew.LoadBoard(src)
    for d in list(b.GetDrawings()):
        if d.GetClass() == 'PCB_TEXT' and d.GetText() in {t[0] for t in TEXTS}:
            b.Remove(d)
    for text, x, y, size, just, rot in TEXTS:
        t = pcbnew.PCB_TEXT(b)
        t.SetText(text)
        t.SetLayer(pcbnew.F_SilkS)
        t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
        t.SetTextThickness(MM(max(0.15, size * 0.15)))
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT if just == 'left' else pcbnew.GR_TEXT_H_ALIGN_CENTER)
        t.SetTextAngleDegrees(rot)
        t.SetPosition(kxy(x, y))
        b.Add(t)
    b.Save(dst)
    print(f'brand: {len(TEXTS)} silk texts')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
    sys.stdout.flush()
    os._exit(0)
