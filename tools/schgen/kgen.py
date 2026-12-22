"""Tiny KiCad 7 schematic generator: places symbols on a grid and connects
every pin with a label / power symbol / no-connect at its endpoint."""
import re, uuid, math, os

KLIB = '/usr/share/kicad/symbols'
PROJECT = 'comm-bridge'
GRID = 1.27

_NS = uuid.UUID('6f1d7c1e-5b0a-4c57-9b7e-0c0b1d9e2a10')
_n = [0]
def U(key=None):
    """Stable ids: the same key gives the same id on every build, so the board keeps its links
    to the symbols. Items without a key (wires, pins, text) are numbered in build order."""
    if key is None:
        _n[0] += 1
        key = f'item{_n[0]}'
    return str(uuid.uuid5(_NS, key))

def snap(v):
    return round(round(v / GRID) * GRID, 4)

# ---------------------------------------------------------------- library
_libcache = {}
def _lib_text(lib):
    if lib not in _libcache:
        _libcache[lib] = open(f'{KLIB}/{lib}.kicad_sym').read()
    return _libcache[lib]

def _balanced(s, i):
    d = 0; j = i; instr = False
    while True:
        c = s[j]
        if instr:
            if c == '\\': j += 1
            elif c == '"': instr = False
        else:
            if c == '"': instr = True
            elif c == '(': d += 1
            elif c == ')':
                d -= 1
                if d == 0: return s[i:j+1]
        j += 1

def _find_top(s, name):
    key = f'(symbol "{name}"'
    i = 0
    while True:
        i = s.find(key, i)
        if i < 0: raise KeyError(name)
        # top-level symbols are indented by 2 spaces in kicad 7 libs
        if s[i-3:i] in ('\n  ', ) or s[i-2:i] == '  ' and s[i-3] == '\n':
            return _balanced(s, i)
        i += 1

def lib_symbol(libid, custom=None):
    """Return flattened symbol text named libid (lib:name)."""
    lib, name = libid.split(':')
    if custom and libid in custom:
        txt = custom[libid]
    else:
        txt = _find_top(_lib_text(lib), name)
        m = re.match(r'\(symbol "[^"]+" \(extends "([^"]+)"\)', txt)
        if m:
            base = _find_top(_lib_text(lib), m.group(1))
            # replace properties in base by derived ones
            for prop in re.findall(r'\(property "([^"]+)"', txt):
                dp = re.search(r'\(property "%s".*?\n    \)' % re.escape(prop), txt, re.S)
                bp = re.search(r'\(property "%s".*?\n    \)' % re.escape(prop), base, re.S)
                if dp and bp:
                    base = base.replace(bp.group(0), dp.group(0))
            base = base.replace(f'(symbol "{m.group(1)}_', f'(symbol "{name}_')
            base = base.replace(f'(symbol "{m.group(1)}"', f'(symbol "{name}"', 1)
            txt = base
    # rename top to lib:name
    txt = txt.replace(f'(symbol "{name}"', f'(symbol "{libid}"', 1)
    return txt

def pins_of(symtxt):
    """list of dict(number,name,type,x,y,angle,length) for unit 1/0, style 1."""
    out = []
    for sub in re.finditer(r'\(symbol "[^"]*_(\d+)_(\d+)"', symtxt):
        unit, style = int(sub.group(1)), int(sub.group(2))
        if style not in (0, 1) or unit not in (0, 1):
            continue
        body = _balanced(symtxt, sub.start())
        for p in re.finditer(r'\(pin (\w+) (\w+)', body):
            pb = _balanced(body, p.start())
            at = re.search(r'\(at ([-\d.]+) ([-\d.]+) ?([-\d.]*)\)', pb)
            nm = re.search(r'\(name "([^"]*)"', pb).group(1)
            no = re.search(r'\(number "([^"]*)"', pb).group(1)
            hidden = ' hide' in pb.split('(name')[0]
            out.append(dict(number=no, name=nm, type=p.group(1), x=float(at.group(1)),
                            y=float(at.group(2)), angle=float(at.group(3) or 0), hidden=hidden))
    return out

def bbox(symtxt):
    xs, ys = [], []
    for m in re.finditer(r'\((?:start|end|at|xy) ([-\d.]+) ([-\d.]+)', symtxt):
        xs.append(float(m.group(1))); ys.append(float(m.group(2)))
    # ignore property positions
    return min(xs), max(xs), min(ys), max(ys)

def body_bbox(symtxt):
    """Bounding box of the drawn body only (no pins, no property anchors)."""
    t = symtxt
    for kw in ('(pin ', '(property '):
        while True:
            m = re.search(re.escape(kw) + r'(?=\w|")', t)
            if not m: break
            blk = _balanced(t, m.start())
            t = t[:m.start()] + t[m.start() + len(blk):]
    xs, ys = [], []
    for m in re.finditer(r'\((?:start|end|mid|xy|center) ([-\d.]+) ([-\d.]+)', t):
        xs.append(float(m.group(1))); ys.append(float(m.group(2)))
    for m in re.finditer(r'\(circle \(center ([-\d.]+) ([-\d.]+)\) \(radius ([-\d.]+)', t):
        cx, cy, r = map(float, m.groups()); xs += [cx - r, cx + r]; ys += [cy - r, cy + r]
    if not xs: return bbox(symtxt)
    return min(xs), max(xs), min(ys), max(ys)

# ---------------------------------------------------------------- custom symbols
def make_ic(libid, left, right, ref='U', value=None, footprint='', datasheet='', desc=''):
    """left/right: list of (number, name, type) or None for a gap."""
    lib, name = libid.split(':')
    maxl = max([len(p[1]) for p in left if p] + [1])
    maxr = max([len(p[1]) for p in right if p] + [1])
    w = snap(max(10.16, (maxl + maxr) * 1.27 + 5.08))
    w = math.ceil(w / 2.54) * 2.54
    n = max(len(left), len(right))
    h = (n + 1) * 2.54
    top = snap(h / 2); top = math.ceil(top / 2.54) * 2.54
    pins = []
    def add(side, lst):
        for i, p in enumerate(lst):
            if not p: continue
            y = top - 2.54 * (i + 1)
            if side == 'L':
                x, a = -w / 2 - 2.54, 0
            else:
                x, a = w / 2 + 2.54, 180
            num, nm, typ = p
            pins.append(f'      (pin {typ} line (at {x:g} {y:g} {a}) (length 2.54)\n'
                        f'        (name "{nm}" (effects (font (size 1.27 1.27))))\n'
                        f'        (number "{num}" (effects (font (size 1.27 1.27))))\n      )')
    add('L', left); add('R', right)
    bot = top - 2.54 * (n + 1)
    txt = f'''  (symbol "{name}" (pin_names (offset 1.016)) (in_bom yes) (on_board yes)
    (property "Reference" "{ref}" (at {-w/2:g} {top+1.27:g} 0)
      (effects (font (size 1.27 1.27)) (justify left))
    )
    (property "Value" "{value or name}" (at {-w/2:g} {bot-1.27:g} 0)
      (effects (font (size 1.27 1.27)) (justify left))
    )
    (property "Footprint" "{footprint}" (at 0 0 0)
      (effects (font (size 1.27 1.27)) hide)
    )
    (property "Datasheet" "{datasheet}" (at 0 0 0)
      (effects (font (size 1.27 1.27)) hide)
    )
    (property "Description" "{desc}" (at 0 0 0)
      (effects (font (size 1.27 1.27)) hide)
    )
    (symbol "{name}_0_1"
      (rectangle (start {-w/2:g} {top:g}) (end {w/2:g} {bot:g})
        (stroke (width 0.254) (type default))
        (fill (type background))
      )
    )
    (symbol "{name}_1_1"
{chr(10).join(pins)}
    )
  )'''
    return libid, txt

# ---------------------------------------------------------------- schematic objects
def fmt_prop(name, val, x, y, hide=False, ang=0):
    h = ' hide' if hide else ''
    return (f'    (property "{name}" "{val}" (at {x:g} {y:g} {ang})\n'
            f'      (effects (font (size 1.27 1.27)){h})\n    )')

class Part:
    def __init__(self, ref, libid, value, fp='', nets=None, dnp=False, mpn='', note=''):
        self.ref, self.libid, self.value, self.fp = ref, libid, value, fp
        self.nets = nets or {}
        self.dnp, self.mpn, self.note = dnp, mpn, note

POWER_SYMS = {'GND': 'power:GND', '+3V3': 'power:+3V3', '+5V': 'power:+5V'}

class Sheet:
    def __init__(self, name, fname, title, paper='A3'):
        self.name, self.fname, self.title, self.paper = name, fname, title, paper
        self.groups = []   # (title, [parts])
        self.notes = []
        self.uuid = U('page:' + fname)
        self.sheet_uuid = U('sheet:' + fname)

    def group(self, title, parts, note=None):
        self.groups.append((title, parts, note))

class Project:
    def __init__(self, title, rev, custom):
        self.title, self.rev = title, rev
        self.custom = dict(custom)
        self.sheets = []
        self.root_uuid = U('root')

    def all_parts(self):
        for s in self.sheets:
            for g in s.groups:
                for p in g[1]:
                    yield s, p

    def check(self):
        """Validate every pin of every part is assigned a net; return net map."""
        errs = []
        refs = set()
        for s, p in self.all_parts():
            if p.ref in refs: errs.append(f'dup ref {p.ref}')
            refs.add(p.ref)
            sym = lib_symbol(p.libid, self.custom)
            pins = pins_of(sym)
            nums = {q['number'] for q in pins}
            for k in p.nets:
                if k not in nums: errs.append(f'{p.ref}: no pin {k} (has {sorted(nums)})')
            for q in pins:
                if q['number'] not in p.nets and not q['hidden']:
                    errs.append(f'{p.ref}: pin {q["number"]} ({q["name"]}) unassigned')
        return errs

    def write(self, outdir):
        os.makedirs(outdir, exist_ok=True)
        # which nets span sheets
        netsheets = {}
        for s, p in self.all_parts():
            for n in p.nets.values():
                if n in ('NC',) or n in POWER_SYMS: continue
                netsheets.setdefault(n, set()).add(s.name)
        glob = {n for n, ss in netsheets.items() if len(ss) > 1}
        # power-source analysis for PWR_FLAG
        drivers, sinks = set(), set()
        for s, p in self.all_parts():
            for q in pins_of(lib_symbol(p.libid, self.custom)):
                n = p.nets.get(q['number'])
                if not n or n == 'NC': continue
                if q['type'] == 'power_out': drivers.add(n)
                if q['type'] == 'power_in': sinks.add(n)
        for n in POWER_SYMS: sinks.add(n)
        self.flag_nets = sorted(sinks - drivers)
        for i, s in enumerate(self.sheets):
            self._write_sheet(s, i + 2, glob, outdir, flags=(i == 0))
        self._write_root(outdir)
        self._write_aux(outdir)
        return glob

    def _instances(self, s, ref):
        return (f'    (instances\n      (project "{PROJECT}"\n        (path "/{self.root_uuid}/{s.sheet_uuid}"\n'
                f'          (reference "{ref}") (unit 1)\n        )\n      )\n    )')

    def _write_sheet(self, s, page, glob, outdir, flags=False):
        items = []
        used = set()
        W, H = {'A4': (297, 210), 'A3': (420, 297), 'A2': (594, 420), 'A1': (841, 594), 'A0': (1189, 841)}[s.paper]
        x0, y0 = 20.32, 30.48
        x, y = x0, y0
        rowh = 0
        maxy = 0
        def label_len(n):
            return len(n) * 1.27 + 5
        def place_power(net, px, py, outdir_ang):
            libid = POWER_SYMS[net]
            used.add(libid)
            base = 270 if net == 'GND' else 90
            rot = int((outdir_ang - base) % 360)
            r = '#PWR' + str(next(self._pwrcount))
            items.append(f'''  (symbol (lib_id "{libid}") (at {px:g} {py:g} {rot}) (unit 1)
    (in_bom yes) (on_board yes) (dnp no) (uuid {U()})
{fmt_prop("Reference", r, px, py, hide=True)}
{fmt_prop("Value", net, px, py + (3.81 if net=='GND' else -3.81), hide=(rot not in (0,)))}
{fmt_prop("Footprint", "", px, py, hide=True)}
{fmt_prop("Datasheet", "", px, py, hide=True)}
    (pin "1" (uuid {U()}))
{self._instances(s, r)}
  )''')
        def place_label(net, px, py, ang):
            just = 'left' if ang in (0, 90) else 'right'
            if net in glob:
                items.append(f'''  (global_label "{net}" (shape passive) (at {px:g} {py:g} {ang}) (fields_autoplaced)
    (effects (font (size 1.27 1.27)) (justify {just}))
    (uuid {U()})
    (property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {px:g} {py:g} 0)
      (effects (font (size 1.27 1.27)) hide)
    )
  )''')
            else:
                items.append(f'''  (label "{net}" (at {px:g} {py:g} {ang}) (fields_autoplaced)
    (effects (font (size 1.27 1.27)) (justify {just} bottom))
    (uuid {U()})
  )''')
        for gtitle, parts, note in s.groups:
            # layout group: parts in a row, wrap
            # every group starts a new row
            if x != x0:
                x = x0; y += rowh + 17.78; rowh = 0
            title_y = y - 7.62
            items.append(f'  (text "{gtitle}" (at {x:g} {title_y:g} 0)\n    (effects (font (size 2.54 2.54) (thickness 0.508) bold) (justify left bottom))\n    (uuid {U()})\n  )')
            if note:
                items.append(f'  (text "{note}" (at {x:g} {title_y+3.2:g} 0)\n    (effects (font (size 1.27 1.27)) (justify left bottom))\n    (uuid {U()})\n  )')
            for p in parts:
                sym = lib_symbol(p.libid, self.custom)
                used.add(p.libid)
                pins = pins_of(sym)
                bx0, bx1, by0, by1 = bbox(sym)
                ln = max([label_len(p.nets.get(q['number'], '')) for q in pins] + [6])
                lpins = [q for q in pins if q['angle'] == 0]
                rpins = [q for q in pins if q['angle'] == 180]
                lnl = max([label_len(p.nets.get(q['number'], '')) for q in lpins] + [0])
                lnr = max([label_len(p.nets.get(q['number'], '')) for q in rpins] + [0])
                wl = lnl if lpins else 1.27
                wr = lnr if rpins else 1.27
                tw = (bx1 - bx0) + wl + wr + 7.62
                tw = max(tw, 15.24)
                lnv = max([label_len(p.nets.get(q['number'], '')) for q in pins if q['angle'] in (90, 270)] + [0])
                th = (by1 - by0) + 2 * lnv + 7.62 if lnv else (by1 - by0) + 10.16
                if x + tw > W - 15 and x > x0:
                    x = x0; y += rowh + 12.7; rowh = 0
                cx = snap(x + wl - bx0 + 2.54)
                top_ext = lnv if any(q['angle'] == 270 for q in pins) else 5.08
                cy = snap(y + top_ext + by1 + (3.81 if note else 0))
                props = [fmt_prop('Reference', p.ref, cx + bx1 + 1.27, cy - by1 - 1.27),
                         fmt_prop('Value', p.value, cx + bx1 + 1.27, cy - by0 + 2.54),
                         fmt_prop('Footprint', p.fp, cx, cy, hide=True),
                         fmt_prop('Datasheet', '', cx, cy, hide=True)]
                if p.mpn: props.append(fmt_prop('MPN', p.mpn, cx, cy, hide=True))
                if p.note: props.append(fmt_prop('Note', p.note, cx, cy, hide=True))
                pinl = '\n'.join(f'    (pin "{q["number"]}" (uuid {U()}))' for q in pins)
                dnp = 'yes' if p.dnp else 'no'
                items.append(f'''  (symbol (lib_id "{p.libid}") (at {cx:g} {cy:g} 0) (unit 1)
    (in_bom yes) (on_board yes) (dnp {dnp}) (uuid {U()})
{chr(10).join(props)}
{pinl}
{self._instances(s, p.ref)}
  )''')
                # connections
                seen = set()
                for q in pins:
                    if q['hidden']: continue
                    px, py = snap(cx + q['x']), snap(cy - q['y'])
                    net = p.nets[q['number']]
                    out = int((q['angle'] + 180) % 360)
                    if (px, py) in seen: continue
                    seen.add((px, py))
                    if net == 'NC':
                        items.append(f'  (no_connect (at {px:g} {py:g}) (uuid {U()}))')
                    elif net in POWER_SYMS:
                        place_power(net, px, py, out)
                    else:
                        place_label(net, px, py, out)
                x += tw + 2.54
                rowh = max(rowh, th + (3.81 if note else 0))
                maxy = max(maxy, y + rowh)
            x += 7.62
        # PWR_FLAGs on first sheet
        if flags and self.flag_nets:
            fy = snap(maxy + 22.86)
            fx = x0
            maxy = fy + 10
            items.append(f'  (text "Power flags (ERC)" (at {fx:g} {fy-10:g} 0)\n    (effects (font (size 1.27 1.27)) (justify left bottom))\n    (uuid {U()})\n  )')
            for n in self.flag_nets:
                used.add('power:PWR_FLAG')
                r = '#FLG' + str(next(self._flgcount))
                items.append(f'''  (symbol (lib_id "power:PWR_FLAG") (at {fx:g} {fy:g} 0) (unit 1)
    (in_bom yes) (on_board yes) (dnp no) (uuid {U()})
{fmt_prop("Reference", r, fx, fy - 5, hide=True)}
{fmt_prop("Value", "PWR_FLAG", fx, fy - 3.81, hide=True)}
{fmt_prop("Footprint", "", fx, fy, hide=True)}
{fmt_prop("Datasheet", "", fx, fy, hide=True)}
    (pin "1" (uuid {U()}))
{self._instances(s, r)}
  )''')
                if n in POWER_SYMS:
                    place_power(n, fx, fy, 270)
                else:
                    place_label(n, fx, fy, 270)
                fx += 12.7
                if fx > W - 30: fx = x0; fy -= 15
        order = ['A4', 'A3', 'A2', 'A1', 'A0']
        if maxy > H - 40 and s.paper != 'A0':
            s.paper = order[order.index(s.paper) + 1]
            return self._write_sheet(s, page, glob, outdir, flags)
        libs = '\n'.join(lib_symbol(l, self.custom) for l in sorted(used))
        libs = '\n'.join('  ' + ln for ln in libs.split('\n'))
        txt = f'''(kicad_sch (version 20230121) (generator eeschema)
  (uuid {s.uuid})
  (paper "{s.paper}")
  (title_block
    (title "{self.title}: {s.title}")
    (date "2026-12-19")
    (rev "{self.rev}")
    (comment 1 "Generated draft. Check every value against datasheets before layout.")
  )
  (lib_symbols
{libs}
  )
{chr(10).join(items)}
)
'''
        open(os.path.join(outdir, s.fname), 'w').write(txt)

    def _write_root(self, outdir):
        """Index sheet (A4): sheet symbols on an even grid, notes block beside the title block."""
        import pack, wgen
        ax0, ay0, ax1, ay1 = pack.area('A4')
        tz = pack.tb_zone('A4')
        items = []
        def rect(x0, y0, x1, y1):
            items.append(f'  (rectangle (start {x0:g} {y0:g}) (end {x1:g} {y1:g})\n'
                         f'    (stroke (width 0.2) (type dash) (color 120 120 120 1))\n    (fill (type none))\n    (uuid {U()})\n  )')
        def text(t, x, y, size, bold=False):
            b_ = ' (thickness 0.4) bold' if bold else ''
            items.append(f'  (text "{t}" (at {x:g} {y:g} 0)\n    (effects (font (size {size} {size}){b_}) (justify left bottom))\n    (uuid {U()})\n  )')
        # sheets block
        by1 = tz[1] - pack.GAP
        rect(ax0, ay0, ax1, by1)
        text('Sheets', ax0 + 3, ay0 + 4.6, pack.TITLE_H, True)
        cols, sw, sh = 4, 48.0, 24.0
        rows = -(-len(self.sheets) // cols)
        gx = (ax1 - ax0 - cols * sw) / (cols + 1)
        top = ay0 + 8.0
        gy = (by1 - top - rows * sh) / (rows + 1)
        for i, s in enumerate(self.sheets):
            x = round(ax0 + gx + (i % cols) * (sw + gx), 2)
            y = round(top + gy + (i // cols) * (sh + gy), 2)
            items.append(f'''  (sheet (at {x:g} {y:g}) (size {sw:g} {sh:g}) (fields_autoplaced)
    (stroke (width 0.1524) (type solid))
    (fill (color 0 0 0 0.0000))
    (uuid {s.sheet_uuid})
    (property "Sheetname" "{s.name}" (at {x:g} {y-0.7:g} 0)
      (effects (font (size 1.27 1.27)) (justify left bottom))
    )
    (property "Sheetfile" "{s.fname}" (at {x:g} {y+sh+0.6:g} 0)
      (effects (font (size 1.27 1.27)) (justify left top))
    )
    (instances
      (project "{PROJECT}"
        (path "/{self.root_uuid}" (page "{i+2}"))
      )
    )
  )''')
            for j, ln in enumerate(pack.wrap(s.title, sw - 4, 1.0)):
                text(ln, x + 2, y + 6 + j * 2.4, 1.27)
        # notes block
        nx1 = tz[0] - pack.GAP
        rect(ax0, tz[1], nx1, ay1)
        text('Notes', ax0 + 3, tz[1] + 4.6, pack.TITLE_H, True)
        ty = tz[1] + 8.2
        for n in getattr(self, 'root_notes', []):
            for ln in pack.wrap(n, nx1 - ax0 - 6, 0.92):
                text(ln, ax0 + 3, ty, 1.1); ty += 2.2
        assert ty - 2.2 < ay1 - 1, 'index sheet notes do not fit'
        txt = f'''(kicad_sch (version 20230121) (generator eeschema)
  (uuid {self.root_uuid})
  (paper "A4")
{wgen.title_block('Sheet index', self.rev, self.date)}
  (lib_symbols)
{chr(10).join(items)}
  (sheet_instances
    (path "/" (page "1"))
  )
)
'''
        open(os.path.join(outdir, f'{PROJECT}.kicad_sch'), 'w').write(txt)

    def _write_aux(self, outdir):
        # project-local symbol library with custom symbols
        lib = '(kicad_symbol_lib (version 20220914) (generator kgen)\n'
        for libid, txt in self.custom.items():
            lib += txt + '\n'
        lib += ')\n'
        open(os.path.join(outdir, f'{PROJECT}.kicad_sym'), 'w').write(lib)
        open(os.path.join(outdir, 'sym-lib-table'), 'w').write(
            '(sym_lib_table\n  (version 7)\n  (lib (name "comm-bridge")(type "KiCad")(uri "${KIPRJMOD}/comm-bridge.kicad_sym")(options "")(descr "Project symbols"))\n)\n')
        if not os.path.exists(os.path.join(outdir, f'{PROJECT}.kicad_pro')):
            open(os.path.join(outdir, f'{PROJECT}.kicad_pro'), 'w').write(
                '{\n  "meta": {\n    "filename": "comm-bridge.kicad_pro",\n    "version": 1\n  }\n}\n')

import itertools
Project._pwrcount = itertools.count(1)
Project._flgcount = itertools.count(1)
