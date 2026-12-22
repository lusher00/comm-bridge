#!/usr/bin/env python3
"""Build the JLC fabrication package from the board.

Writes <out>/gerbers (Gerbers, Excellon drill with maps, job file), <out>/comm-bridge-gerbers-jlc.zip
(the file to upload to JLC) and <out>/assembly:
  comm-bridge-bom-jlc.csv   Comment, Designator, Footprint, LCSC Part #, Qty (JLC-assembled parts)
  comm-bridge-cpl-jlc.csv   Designator, Mid X, Mid Y, Layer, Rotation (same parts)
  comm-bridge-hand-fit.csv  through-hole and edge-launch parts Ryan fits by hand
Left out of both BOM and CPL: parts marked exclude-from-BOM or with NP in the value (jumpers, NP caps,
spare-pad test points, mounting and strain-relief holes, the PCB antenna) and hand-fit parts.

LCSC numbers come from lcsc_picks.csv beside this script (Value, Footprint -> LCSC, checked
against JLC's BOM matcher), then from jlc-stock-check.md (tables whose first column is the reference list and
which have an LCSC column holding a C-number); every other line is left for JLC's matcher.

Usage: python3 fab.py <board.kicad_pcb> <out dir> [jlc-stock-check.md]
"""
import csv, glob, os, re, subprocess, sys, zipfile
import pcbnew

T = pcbnew.ToMM
GERBER_LAYERS = 'F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts'


def rotations_db():
    # JLC's viewer uses LCSC footprints, whose zero rotation differs from KiCad's for many
    # packages. Corrections from matthewlai/JLCKicadTools cpl_rotations_db.csv (+ our own).
    rows = []
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'jlc_rotations.csv')) as fh:
        for r in list(csv.reader(fh, skipinitialspace=True))[1:]:
            if r:
                rows.append((re.compile(r[0]), float(r[1])))
    return rows


def jlc_rotation(rows, fpname, rot):
    for pat, add in rows:
        if pat.search(fpname):
            return (rot + add) % 360
    return rot % 360


# Parts JLC can't fit on Economic PCBA; Ryan fits them with preheater and hot air.
HAND_FIT = {'D202'}  # every WS2812-family LED is 'Standard Only' at JLC


def refs_of(cell):
    out = []
    for part in re.split(r'[,\s]+', cell.strip()):
        m = re.fullmatch(r'([A-Z]+)(\d+)-(?:[A-Z]+)?(\d+)', part)
        if m:
            out += [f'{m.group(1)}{n}' for n in range(int(m.group(2)), int(m.group(3)) + 1)]
        elif re.fullmatch(r'[A-Z]+\d+', part):
            out.append(part)
    return out


def lcsc_map(md):
    m = {}
    if not md or not os.path.exists(md):
        return m
    head = None
    for line in open(md):
        if not line.startswith('|'):
            head = None
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if head is None:
            head = cells
            continue
        if set(''.join(cells)) <= set('-: '):
            continue
        if 'LCSC' not in head:
            continue
        num = re.search(r'\bC\d{3,}\b', cells[head.index('LCSC')])
        if num:
            for r in refs_of(cells[0]):
                m[r] = num.group(0)
    return m


def picks_map():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lcsc_picks.csv')
    if not os.path.exists(path):
        return {}
    return {(r['Value'], r['Footprint']): (r['LCSC'], r['Part']) for r in csv.DictReader(open(path))}


def fp_name(f):
    return str(f.GetFPID().GetLibItemName())


def main(board_path, out, md=None):
    ger, asm = os.path.join(out, 'gerbers'), os.path.join(out, 'assembly')
    os.makedirs(ger, exist_ok=True)
    os.makedirs(asm, exist_ok=True)
    subprocess.run(['kicad-cli', 'pcb', 'export', 'gerbers', '--layers', GERBER_LAYERS, '--subtract-soldermask',
                    '-o', ger + '/', board_path], check=True, stdout=subprocess.DEVNULL)
    subprocess.run(['kicad-cli', 'pcb', 'export', 'drill', '--format', 'excellon', '--excellon-separate-th',
                    '--generate-map', '--map-format', 'gerberx2', '--drill-origin', 'absolute',
                    '-o', ger + '/', board_path], check=True, stdout=subprocess.DEVNULL)

    # the upload JLC wants: one flat zip with the layer Gerbers and the two drill files only
    # (no drill maps or job file)
    with zipfile.ZipFile(os.path.join(out, 'comm-bridge-gerbers-jlc.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sorted(glob.glob(os.path.join(ger, '*'))):
            if not (f.endswith('drl_map.gbr') or f.endswith('.gbrjob')):
                z.write(f, os.path.basename(f))

    lcsc = lcsc_map(md)
    picks = picks_map()
    b = pcbnew.LoadBoard(board_path)
    ox = b.GetDesignSettings().GetAuxOrigin()
    # board lower-left corner = CPL origin (outline geometry, not inflated by the line width)
    xs, ys = [], []
    for d in b.GetDrawings():
        if d.GetLayer() == pcbnew.Edge_Cuts:
            bb = d.GetBoundingBox()
            w = d.GetWidth() // 2
            xs += [bb.GetLeft() + w, bb.GetRight() - w]
            ys += [bb.GetTop() + w, bb.GetBottom() - w]
    x0, y1 = min(xs), max(ys)
    rots = rotations_db()
    groups, cpl, hand = {}, [], []
    for f in sorted(b.GetFootprints(), key=lambda f: (re.sub(r'\d', '', f.GetReference()),
                                                         int(re.sub(r'\D', '', f.GetReference()) or 0))):
        ref, val, attr = f.GetReference(), f.GetValue(), f.GetAttributes()
        if attr & pcbnew.FP_EXCLUDE_FROM_BOM or re.search(r'\bNP\b', val) or attr & pcbnew.FP_BOARD_ONLY:
            continue
        if attr & pcbnew.FP_THROUGH_HOLE or 'EdgeMount' in fp_name(f) or ref in HAND_FIT:
            hand.append((ref, val, fp_name(f)))
            continue
        num, part = picks.get((val, fp_name(f)), ('', ''))
        num = num or lcsc.get(ref, '')
        # one BOM line per LCSC part: JLC leaves a part that sits on two lines unconfirmed
        key = num or (val, fp_name(f))
        g = groups.setdefault(key, {'val': val, 'fp': fp_name(f), 'num': num, 'refs': []})
        g['refs'].append(ref)
        if g['val'] != val:      # lines merged across values (net-named test loops): name the part
            g['val'] = part or g['val']
        if g['fp'] != fp_name(f):  # same part on R_ and L_ pads: JLC reads two footprints as two parts
            size = re.search(r'_(\d{4})_', fp_name(f))
            g['fp'] = size.group(1) if size else g['fp']
        p = f.GetPosition()
        # same frame as the gerbers (absolute page coords, Y up), so JLC needs no alignment
        cpl.append((ref, f'{T(p.x):.3f}mm', f'{-T(p.y):.3f}mm',
                    'Bottom' if f.IsFlipped() else 'Top', f'{jlc_rotation(rots, fp_name(f), f.GetOrientationDegrees()):.1f}'))
    with open(os.path.join(asm, 'comm-bridge-bom-jlc.csv'), 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['Comment', 'Designator', 'Footprint', 'LCSC Part #', 'Qty'])
        for g in groups.values():
            w.writerow([g['val'], ','.join(g['refs']), g['fp'], g['num'], len(g['refs'])])
    with open(os.path.join(asm, 'comm-bridge-cpl-jlc.csv'), 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
        w.writerows(cpl)
    with open(os.path.join(asm, 'comm-bridge-hand-fit.csv'), 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['Designator', 'Value', 'Footprint'])
        w.writerows(hand)
    have = sum(1 for g in groups.values() if g['num'])
    print(f'fab: {len(groups)} BOM lines ({have} with LCSC numbers), {len(cpl)} placements, {len(hand)} hand-fit')


if __name__ == '__main__':
    main(*sys.argv[1:4])
    sys.stdout.flush()
    os._exit(0)
