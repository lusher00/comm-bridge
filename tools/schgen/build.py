"""Build the wired schematic: python3 build.py <outdir>"""
import sys, os, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design, layout
import wgen, pack
from wgen import Canvas, write_canvas, custom_power, POWER

REV, DATE = 'A', '2026-12-19'
wgen.TITLE_BLOCK.update(company='Ryan Lush', comments=[
    'comm-bridge: ESP32-S3 + SX1262 multi-protocol bridge',
    'github.com/lusher00/comm-bridge',
    'Draft 2. Not released for fabrication.'])

def main(out):
    os.makedirs(out, exist_ok=True)
    proj = design.proj
    custom_power(proj.custom)
    # nets on more than one sheet get global labels
    netsheets = {}
    for s, p in proj.all_parts():
        for n in p.nets.values():
            if n == 'NC' or n in POWER: continue
            netsheets.setdefault(n, set()).add(s.name)
    glob = {n for n, ss in netsheets.items() if len(ss) > 1}
    problems, warnings, rules = [], [], []
    for s in proj.sheets:
        fn = getattr(layout, s.fname.split('.')[0], None)
        if fn is None:
            problems.append(f'{s.name}: no layout yet'); continue
        cv = Canvas(proj, s, paper=getattr(fn, 'paper', 'A3'))
        fn(cv)
        miss = cv.check_unplaced()
        if miss: problems.append(f'{s.name}: unplaced {miss}')
        cv.autoconnect()
        tree = getattr(fn, 'tree', ('col', list(range(len(cv.blocks)))))
        problems += pack.pack(cv, tree)
        segs, juncs = write_canvas(cv, proj, out, glob, REV, DATE)
        rules += pack.pin_rule(cv, segs) + pack.overlaps(cv, segs)
        d = cv.dangling(segs)
        if d: problems.append(f'{s.name}: dangling wire ends {d[:6]}')
    proj.rev, proj.date = REV, DATE
    proj.sheets = [s for s in proj.sheets if hasattr(layout, s.fname.split('.')[0])]
    proj._write_root(out)
    proj._write_aux(out)
    if rules: print(f'{len(rules)} drawing rule violations:\n  ' + '\n  '.join(rules))
    print('\n'.join(problems) or 'layout OK')
    return 1 if problems or rules else 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else '/tmp/cb'))
