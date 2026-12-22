"""Wired schematic writer for KiCad 7.

design.py describes every part and the net on each of its pins (the intent).
layout.py places the parts on sheets and draws the wires. This module turns
that into .kicad_sch files. Pins that layout.py leaves untouched get a
default connection (power symbol, no-connect, or a net label on a short stub),
so every pin ends up connected; verify.py then checks the KiCad netlist
against the intent.
"""
import math, os, re, itertools
from kgen import lib_symbol, pins_of, bbox, U, fmt_prop, PROJECT

G = 2.54

def r4(v):
    return round(v, 3)

# power nets drawn with power symbols: net -> lib id
POWER = {'GND': 'power:GND', '+3V3': 'power:+3V3', '+5V': 'power:+5V', '+24V': 'power:+24V',
         'VBUS': 'power:VBUS', 'ISO_GND': 'comm-bridge:ISO_GND', 'VISO': 'comm-bridge:VISO'}
GROUND_NETS = {'GND', 'ISO_GND'}

DIRS = {'right': (1, 0), 'left': (-1, 0), 'up': (0, -1), 'down': (0, 1)}

def _rot(dx, dy, rot):
    a = math.radians(rot)
    c, s = round(math.cos(a)), round(math.sin(a))
    return dx * c + dy * s, -dx * s + dy * c

class Placed:
    def __init__(self, part, libid, x, y, rot, sym, mirror=False):
        self.part, self.libid, self.x, self.y, self.rot, self.sym = part, libid, x, y, rot, sym
        self.mirror = mirror
        self.text_left = False
        self.pins = {}
        for q in pins_of(sym):
            mx = -1 if mirror else 1
            dx, dy = _rot(mx * q['x'], -q['y'], rot)
            # outward direction: opposite of the pin's own direction
            a = math.radians(q['angle'])
            ox, oy = -round(math.cos(a)) * mx, round(math.sin(a))  # screen coords (y down)
            ox, oy = _rot(ox, oy, rot)
            self.pins.setdefault(q['number'], dict(q, wx=r4(x + dx), wy=r4(y + dy), out=(ox, oy)))

class Canvas:
    def __init__(self, proj, sheet, paper='A3'):
        self.proj, self.sheet, self.paper = proj, sheet, paper
        self.parts = {p.ref: p for g in sheet.groups for p in g[1]}
        self.placed = {}
        self.wires = []      # (x1,y1,x2,y2)
        self.labels = []     # (net, x, y, dir)
        self.pwr = []        # (net, x, y)
        self.ncs = []
        self.texts = []      # (text, x, y, size, bold)
        self.rects = []      # (x1,y1,x2,y2,title)
        self.extra_syms = [] # (libid, x, y, rot, ref, value)
        self.blocks = []     # dict(title, note); set by box()
        self.cur = None      # index of the block being drawn
        self.tags = {k: [] for k in ('wires', 'labels', 'pwr', 'ncs', 'texts', 'extra_syms')}

    # ------------------------------------------------------------ placement
    def place(self, ref, x, y, rot=0, ref_at=None, val_at=None, mirror=False):
        p = self.parts[ref]
        sym = lib_symbol(p.libid, self.proj.custom)
        pl = Placed(p, p.libid, r4(x), r4(y), rot % 360, sym, mirror)
        pl.ref_at, pl.val_at = ref_at, val_at
        pl.block = self.cur
        self.placed[ref] = pl
        return pl

    def two(self, ref, x, y, orient='v', first=None, left=False):
        """Place a 2-pin part with its pin 1 at (x, y).
        orient 'v': body extends downward; 'h': body extends right.
        first: net that should be on pin-1 end (swaps pins if needed)."""
        p = self.parts[ref]
        pins = pins_of(lib_symbol(p.libid, self.proj.custom))
        n1 = p.nets.get('1')
        flip = first is not None and n1 != first
        # Device:R/C/L: pin1 at top (lib y +), pin2 bottom; length L
        sym = lib_symbol(p.libid, self.proj.custom)
        q1 = [q for q in pins if q['number'] == '1'][0]
        q2 = [q for q in pins if q['number'] == '2'][0]
        L = math.hypot(q1['x'] - q2['x'], q1['y'] - q2['y'])
        vertical_lib = abs(q1['x'] - q2['x']) < 0.01
        if vertical_lib:
            rot = {('v', False): 0, ('v', True): 180, ('h', False): 90, ('h', True): 270}[(orient, flip)]
        else:  # horizontal in library with pin1 on the left (LED, diode, jumper)
            rot = {('h', False): 0, ('h', True): 180, ('v', False): 270, ('v', True): 90}[(orient, flip)]
        # centre so the first-end pin lands on (x, y)
        if orient == 'v':
            cx, cy = x, y + G + L / 2
        else:
            cx, cy = x + L / 2, y
        pl = self.place(ref, cx, cy, rot)
        pl.text_left = left
        if orient == 'v':
            # one grid square of wire at each end; the stub ends are the part's terminals
            top = min(pl.pins, key=lambda k: pl.pins[k]['wy'])
            bot = max(pl.pins, key=lambda k: pl.pins[k]['wy'])
            pl.term = {top: (r4(x), r4(y)), bot: (r4(x), r4(y + L + 2 * G))}
            pl.tdir = {top: (0, -1), bot: (0, 1)}
            self.wire((x, y), (x, y + G)); self.wire((x, y + G + L), (x, y + L + 2 * G))
        return pl

    def vlen(self, ref):
        """Grid length of a vertical 2-pin part including its two stubs."""
        p = self.parts[ref]
        q = pins_of(lib_symbol(p.libid, self.proj.custom))
        return round(math.hypot(q[0]['x'] - q[1]['x'], q[0]['y'] - q[1]['y']) / G) + 2

    def P(self, ref, pin):
        pl = self.placed[ref]
        t = getattr(pl, 'term', None)
        if t and str(pin) in t: return t[str(pin)]
        q = pl.pins[str(pin)]
        return (q['wx'], q['wy'])

    def other(self, ref, pin):
        """Pin-2 end if pin=='1' else pin-1 end."""
        return self.P(ref, '2' if str(pin) == '1' else '1')

    def end(self, ref, net):
        """Endpoint of the pin of `ref` carrying `net` (first match)."""
        p = self.parts[ref]
        for k, n in p.nets.items():
            if n == net and k in self.placed[ref].pins:
                return self.P(ref, k)
        raise KeyError(f'{ref} has no pin on {net}')

    def out(self, ref, pin, d=G):
        q = self.placed[ref].pins[str(pin)]
        return (r4(q['wx'] + q['out'][0] * d), r4(q['wy'] + q['out'][1] * d))

    # ------------------------------------------------------------ drawing
    def wire(self, *pts):
        pts = [self._pt(p) for p in pts]
        for a, b in zip(pts, pts[1:]):
            if a == b: continue
            if abs(a[0] - b[0]) > 1e-6 and abs(a[1] - b[1]) > 1e-6:
                # L route: horizontal first
                m = (b[0], a[1])
                self.wires.append((a[0], a[1], m[0], m[1])); self.tags['wires'].append(self.cur)
                self.wires.append((m[0], m[1], b[0], b[1])); self.tags['wires'].append(self.cur)
            else:
                self.wires.append((a[0], a[1], b[0], b[1])); self.tags['wires'].append(self.cur)

    def wire_v(self, a, b):
        """L route, vertical first."""
        a, b = self._pt(a), self._pt(b)
        m = (a[0], b[1])
        self.wire(a, m, b)

    def _pt(self, p):
        if isinstance(p, tuple) and len(p) == 2 and isinstance(p[0], str):
            return self.P(*p)
        return (r4(p[0]), r4(p[1]))

    def power(self, net, pt, d='auto'):
        """Power symbol at pt. d = direction the symbol points (auto: ground down, supply up)."""
        pt = self._pt(pt)
        gnd = net in GROUND_NETS
        if d == 'auto': d = 'down' if gnd else 'up'
        base = {'down': 0, 'right': 90, 'up': 180, 'left': 270} if gnd else {'up': 0, 'left': 90, 'down': 180, 'right': 270}
        self.pwr.append((net, pt[0], pt[1], base[d], d)); self.tags['pwr'].append(self.cur)

    def label(self, net, pt, d='right'):
        pt = self._pt(pt)
        self.labels.append((net, pt[0], pt[1], d)); self.tags['labels'].append(self.cur)

    def nc(self, pt):
        self.ncs.append(self._pt(pt)); self.tags['ncs'].append(self.cur)

    def flag(self, pt):
        """PWR_FLAG one grid square above pt on its own stub (ERC: marks the net as driven)."""
        x, y = self._pt(pt)
        self.wire((x, y), (x, y - G))
        self.extra_syms.append(('power:PWR_FLAG', x, r4(y - G))); self.tags['extra_syms'].append(self.cur)

    def text(self, s, x, y, size=1.27, bold=False):
        self.texts.append((s, x, y, size, bold)); self.tags['texts'].append(self.cur)

    def box(self, title, note=None, w=None):
        """Start a functional block. Everything drawn until the next box() belongs to it.
        pack.py sizes and positions the block outline afterwards."""
        self.blocks.append(dict(title=title, note=note or '', w=w))
        self.cur = len(self.blocks) - 1

    # higher level helpers
    def stub_label(self, ref, pin, d=G * 2, net=None):
        q = self.placed[ref].pins[str(pin)]
        net = net or self.parts[ref].nets[str(pin)]
        e = self.out(ref, pin, d)
        self.wire(self.P(ref, pin), e)
        self.label(net, e, self._dirname(q['out']))

    def stub_power(self, ref, pin, d=None):
        q = self.placed[ref].pins[str(pin)]
        net = self.parts[ref].nets[str(pin)]
        ox, oy = q['out']
        a = self.P(ref, pin)
        d = G if d is None else d
        e = (r4(a[0] + ox * d), r4(a[1] + oy * d))
        self.wire(a, e)
        self.power(net, e, self._dirname((ox, oy)))

    def gnd_below(self, pt, d=0):
        pt = self._pt(pt)
        e = (pt[0], r4(pt[1] + d))
        if d: self.wire(pt, e)
        self.power('GND', e)

    @staticmethod
    def _dirname(v):
        return {(1, 0): 'right', (-1, 0): 'left', (0, -1): 'up', (0, 1): 'down'}[tuple(v)]

    # ------------------------------------------------------------ finishing
    def _points_touched(self):
        s = set()
        for x1, y1, x2, y2 in self.wires:
            s.add((x1, y1)); s.add((x2, y2))
        for n, x, y, d in self.labels: s.add((x, y))
        for n, x, y, *_ in self.pwr: s.add((x, y))
        for x, y in self.ncs: s.add((x, y))
        for l, x, y in self.extra_syms: s.add((x, y))
        return s

    def _on_wire(self, pt):
        x, y = pt
        for x1, y1, x2, y2 in self.wires:
            if x1 == x2 == x and min(y1, y2) <= y <= max(y1, y2): return True
            if y1 == y2 == y and min(x1, x2) <= x <= max(x1, x2): return True
        return False

    def autoconnect(self):
        """Give every untouched visible pin a default connection."""
        touched = self._points_touched()
        for ref, pl in self.placed.items():
            seen = set()
            self.cur = pl.block
            term = getattr(pl, 'term', None)
            if term:
                for num, pt in term.items():
                    if self._term_touched(pt, pl.tdir[num]): continue
                    net = pl.part.nets.get(num)
                    d = self._dirname(pl.tdir[num])
                    if net in POWER: self.power(net, pt, d)
                    else: self.label(net, pt, d)
                continue
            for num, q in pl.pins.items():
                if q['hidden']: continue
                pt = (q['wx'], q['wy'])
                if pt in seen: continue
                seen.add(pt)
                if pt in touched or self._on_wire(pt): continue
                if self._pin_hits_pin(ref, pt): continue
                net = pl.part.nets.get(num)
                if net is None: continue
                if net == 'NC':
                    self.nc(pt)
                elif net in POWER:
                    self.stub_power(ref, num)
                else:
                    self.stub_label(ref, num)

    def _term_touched(self, pt, tdir):
        """Is anything besides the part's own stub connected at a stub end?"""
        n = 0
        for x1, y1, x2, y2 in self.wires:
            if (x1, y1) == pt or (x2, y2) == pt: n += 1
            elif x1 == x2 == pt[0] and min(y1, y2) < pt[1] < max(y1, y2): return True
            elif y1 == y2 == pt[1] and min(x1, x2) < pt[0] < max(x1, x2): return True
        if n >= 2: return True
        for l in self.labels:
            if (l[1], l[2]) == pt: return True
        for p in self.pwr:
            if (p[1], p[2]) == pt: return True
        for e in self.extra_syms:
            if (e[1], e[2]) == pt: return True
        for pl in self.placed.values():
            if getattr(pl, 'term', None): continue
            for q in pl.pins.values():
                if (q['wx'], q['wy']) == pt: return True
        return False

    def _pin_hits_pin(self, ref, pt):
        for r2, p2 in self.placed.items():
            if r2 == ref: continue
            for q in p2.pins.values():
                if (q['wx'], q['wy']) == pt: return True
        return False

    def _split_and_junctions(self):
        # points that may split a wire: all wire endpoints, pins, labels, power
        pts = set()
        for x1, y1, x2, y2 in self.wires:
            pts.add((x1, y1)); pts.add((x2, y2))
        pinpts = set()
        for pl in self.placed.values():
            for q in pl.pins.values():
                pinpts.add((q['wx'], q['wy']))
        pts |= pinpts
        for n, x, y, d in self.labels: pts.add((x, y))
        for n, x, y, *_ in self.pwr: pts.add((x, y))
        for l, x, y in self.extra_syms: pts.add((x, y)); pinpts.add((x, y))
        # remove zero-length and duplicate wires; merge nothing (keep simple)
        segs = set()
        for w in self.wires:
            if (w[0], w[1]) == (w[2], w[3]): continue
            a, b = sorted([(w[0], w[1]), (w[2], w[3])])
            segs.add((a, b))
        out = []
        for a, b in segs:
            inner = [p for p in pts if p != a and p != b and self._between(p, a, b)]
            chain = sorted([a, b] + inner)
            for p, q in zip(chain, chain[1:]):
                out.append((p, q))
        out = sorted(set(out))
        # junctions: count connection degree at each point
        deg = {}
        for a, b in out:
            deg[a] = deg.get(a, 0) + 1
            deg[b] = deg.get(b, 0) + 1
        for p in pinpts:
            if p in deg: deg[p] += 1
        juncs = sorted(p for p, d in deg.items() if d >= 3)
        return out, juncs

    @staticmethod
    def _between(p, a, b):
        if a[0] == b[0] == p[0]:
            return min(a[1], b[1]) < p[1] < max(a[1], b[1])
        if a[1] == b[1] == p[1]:
            return min(a[0], b[0]) < p[0] < max(a[0], b[0])
        return False

    def check_unplaced(self):
        return [r for r in self.parts if r not in self.placed]

    def dangling(self, segs):
        """Wire ends that touch nothing else."""
        cnt = {}
        for a, b in segs:
            cnt[a] = cnt.get(a, 0) + 1; cnt[b] = cnt.get(b, 0) + 1
        other = set()
        for pl in self.placed.values():
            for q in pl.pins.values(): other.add((q['wx'], q['wy']))
        for n, x, y, d in self.labels: other.add((x, y))
        for n, x, y, *_ in self.pwr: other.add((x, y))
        for p in self.ncs: other.add(p)
        for l, x, y in self.extra_syms: other.add((x, y))
        return [p for p, c in cnt.items() if c == 1 and p not in other]


def custom_power(custom):
    """Add ISO_GND and VISO power symbols to the project library dict."""
    from kgen import lib_symbol as ls
    g = ls('power:GND')
    g = (g.replace('(symbol "power:GND"', '(symbol "ISO_GND"').replace('"GND_', '"ISO_GND_')
          .replace('(name "GND"', '(name "ISO_GND"').replace('"Value" "GND"', '"Value" "ISO_GND"')
          .replace('name \\"GND\\"', 'name \\"ISO_GND\\"'))
    v = ls('power:+3V3')
    v = (v.replace('(symbol "power:+3V3"', '(symbol "VISO"').replace('"+3V3_', '"VISO_')
          .replace('(name "+3V3"', '(name "VISO"').replace('"Value" "+3V3"', '"Value" "VISO"')
          .replace('name \\"+3V3\\"', 'name \\"VISO\\"'))
    custom['comm-bridge:ISO_GND'] = '  ' + g
    custom['comm-bridge:VISO'] = '  ' + v


PAPERS = {'A4': (297, 210), 'A3': (420, 297), 'A2': (594, 420)}
_pwr_n = itertools.count(1)


def field_pos(pl):
    """Centre positions of the reference and value texts: (rx, ry, vx, vy, angle)."""
    p = pl.part
    ref = p.ref
    bx0, bx1, by0, by1 = bbox(pl.sym)
    # field placement: beside the body, horizontal text
    vertical = pl.rot in (0, 180)
    w = (bx1 - bx0) if vertical else (by1 - by0)
    h = (by1 - by0) if vertical else (bx1 - bx0)
    vis = [q for q in pl.pins.values() if not q['hidden']]
    npins = len(vis)
    two_pin = False
    if npins == 2:
        span = math.hypot(vis[0]['wx'] - vis[1]['wx'], vis[0]['wy'] - vis[1]['wy'])
        two_pin = span < 12
        vertical = abs(vis[0]['wx'] - vis[1]['wx']) < 0.01
        w = min(bx1 - bx0, by1 - by0)
    fang = 90 if pl.rot in (90, 270) else 0
    CW = 1.22
    def right_of(x0, y0, txt): return (x0 + len(txt) * CW / 2, y0)
    def left_of(x0, y0, txt): return (x0 - len(txt) * CW / 2, y0)
    val = p.value
    if pl.ref_at:
        (rx, ry) = right_of(pl.ref_at[0], pl.ref_at[1], ref)
        va = pl.val_at or (pl.ref_at[0], pl.ref_at[1] + 2.2)
        (vx, vy) = right_of(va[0], va[1], val)
    elif two_pin and vertical and pl.text_left:
        off = max(2.0, w / 2 + 0.9)
        (rx, ry), (vx, vy) = left_of(pl.x - off, pl.y - 1.1, ref), left_of(pl.x - off, pl.y + 1.1, val)
    elif two_pin and vertical:
        off = max(2.0, w / 2 + 0.9)
        (rx, ry), (vx, vy) = right_of(pl.x + off, pl.y - 1.1, ref), right_of(pl.x + off, pl.y + 1.1, val)
    elif two_pin and getattr(pl, 'above', False):   # both texts above a horizontal part
        rx, ry, vx, vy = pl.x, pl.y - (w / 2 + 3.8), pl.x, pl.y - (w / 2 + 1.6)
    elif two_pin:
        o = 2.6 if w < 3.5 else w / 2 + 1.6
        rx, ry, vx, vy = pl.x, pl.y - o, pl.x, pl.y + o + 0.3
    else:
        corners = [_rot((-bx if pl.mirror else bx), -by, pl.rot) for bx in (bx0, bx1) for by in (by0, by1)]
        xs = [pl.x + c[0] for c in corners]; ys = [pl.y + c[1] for c in corners]
        if npins == 0:   # mounting holes
            (rx, ry), (vx, vy) = right_of(pl.x + 2.5, pl.y - 3.6, ref), right_of(pl.x + 2.5, pl.y - 1.4, val)
        elif p.libid == 'Connector:TestPoint':
            (rx, ry), (vx, vy) = right_of(pl.x + 1.6, pl.y - 4.6, ref), right_of(pl.x + 1.6, pl.y - 2.4, val)
        else:
            (rx, ry) = right_of(min(xs), min(ys) - 1.4, ref)
            bot = [q['wx'] for q in vis if q['out'] == (0, 1)]
            top = [q['wx'] for q in vis if q['out'] == (0, -1)]
            side = [q for q in vis if q['out'][1] == 0]
            if not side:   # pins only top/bottom (antenna, test parts): text to the right
                (rx, ry) = right_of(max(xs) + 1.5, pl.y - 1.1, ref)
                (vx, vy) = right_of(max(xs) + 1.5, pl.y + 1.1, val)
            elif bot:
                (vx, vy) = right_of(max(bot) + 1.5, max(ys) - 1.0, val)
            else:
                (vx, vy) = right_of(min(xs), max(ys) + 1.6, val)
            if top and side:
                bl = min(q['wx'] for q in side) + 2.54
                bt = min(q['wy'] for q in vis if q['out'] == (0, -1)) + 2.54
                (rx, ry) = right_of(bl, bt - 1.3, ref)
    if pl.mirror:
        rx, vx = 2 * pl.x - rx, 2 * pl.x - vx
    return rx, ry, vx, vy, fang


TITLE_BLOCK = dict(company='', comments=[])

def title_block(title, rev, date):
    c = ''.join(f'\n    (comment {i} "{t}")' for i, t in enumerate(TITLE_BLOCK['comments'], 1) if t)
    return (f'  (title_block\n    (title "{title}")\n    (date "{date}")\n    (rev "{rev}")\n'
            f'    (company "{TITLE_BLOCK["company"]}"){c}\n  )')


def write_canvas(cv, proj, outdir, glob, rev, date):
    s = cv.sheet
    items, used = [], set()
    segs, juncs = cv._split_and_junctions()
    root = proj.root_uuid

    def inst(ref):
        return (f'    (instances\n      (project "{PROJECT}"\n        (path "/{root}/{s.sheet_uuid}"\n'
                f'          (reference "{ref}") (unit 1)\n        )\n      )\n    )')

    for ref, pl in cv.placed.items():
        p = pl.part
        used.add(p.libid)
        rx, ry, vx, vy, fang = field_pos(pl)
        def prop(name, v, x, y, hide=False):
            h_ = ' hide' if hide else ''
            return (f'    (property "{name}" "{v}" (at {x:g} {y:g} {fang})\n'
                    f'      (effects (font (size 1.27 1.27)){h_})\n    )')
        rj = vj = None
        props = [prop('Reference', ref, r4(rx), r4(ry)), prop('Value', p.value, r4(vx), r4(vy), hide=getattr(pl, 'hide_value', False)),
                 prop('Footprint', p.fp, pl.x, pl.y, hide=True), prop('Datasheet', '', pl.x, pl.y, hide=True)]
        if p.mpn: props.append(prop('MPN', p.mpn, pl.x, pl.y, hide=True))
        if getattr(p, 'lcsc', ''): props.append(prop('LCSC', p.lcsc, pl.x, pl.y, hide=True))
        if p.note: props.append(prop('Note', p.note.replace('"', "'"), pl.x, pl.y, hide=True))
        pinl = '\n'.join(f'    (pin "{n}" (uuid {U()}))' for n in pl.pins)
        mir = ' (mirror y)' if pl.mirror else ''
        items.append(f'''  (symbol (lib_id "{p.libid}") (at {pl.x:g} {pl.y:g} {pl.rot}){mir} (unit 1)
    (in_bom yes) (on_board {'no' if getattr(p, 'off_board', False) else 'yes'}) (dnp {'yes' if p.dnp else 'no'}) (uuid {U('sym:' + ref)})
{chr(10).join(props)}
{pinl}
{inst(ref)}
  )''')
    for libid, x, y in cv.extra_syms:
        used.add(libid)
        r = f'#FLG{next(_pwr_n):03d}'
        items.append(f'''  (symbol (lib_id "{libid}") (at {x:g} {y:g} 0) (unit 1)
    (in_bom yes) (on_board yes) (dnp no) (uuid {U()})
    (property "Reference" "{r}" (at {x:g} {y:g} 0)
      (effects (font (size 1.27 1.27)) hide)
    )
    (property "Value" "PWR_FLAG" (at {x:g} {r4(y-3.8):g} 0)
      (effects (font (size 1.27 1.27)) hide)
    )
    (property "Footprint" "" (at {x:g} {y:g} 0)
      (effects (font (size 1.27 1.27)) hide)
    )
    (property "Datasheet" "" (at {x:g} {y:g} 0)
      (effects (font (size 1.27 1.27)) hide)
    )
    (pin "1" (uuid {U()}))
{inst(r)}
  )''')
    for net, x, y, prot, pd in cv.pwr:
        libid = POWER[net]
        used.add(libid)
        r = f'#PWR{next(_pwr_n):03d}'
        half = len(net) * 0.55
        tx, ty = {'up': (x, y - 3.7), 'down': (x, y + 4.3), 'left': (x - 3.3 - half, y), 'right': (x + 3.3 + half, y)}[pd]
        fang = 90 if prot in (90, 270) else 0
        items.append(f'''  (symbol (lib_id "{libid}") (at {x:g} {y:g} {prot}) (unit 1)
    (in_bom yes) (on_board yes) (dnp no) (uuid {U()})
    (property "Reference" "{r}" (at {x:g} {y:g} 0)
      (effects (font (size 1.27 1.27)) hide)
    )
    (property "Value" "{net}" (at {r4(tx):g} {r4(ty):g} {fang})
      (effects (font (size 1.27 1.27)){' hide' if net == 'GND' else ''})
    )
    (property "Footprint" "" (at {x:g} {y:g} 0)
      (effects (font (size 1.27 1.27)) hide)
    )
    (property "Datasheet" "" (at {x:g} {y:g} 0)
      (effects (font (size 1.27 1.27)) hide)
    )
    (pin "1" (uuid {U()}))
{inst(r)}
  )''')
    for a, b in segs:
        items.append(f'  (wire (pts (xy {a[0]:g} {a[1]:g}) (xy {b[0]:g} {b[1]:g}))\n'
                     f'    (stroke (width 0) (type default))\n    (uuid {U()})\n  )')
    for x, y in juncs:
        items.append(f'  (junction (at {x:g} {y:g}) (diameter 0) (color 0 0 0 0)\n    (uuid {U()})\n  )')
    for x, y in cv.ncs:
        items.append(f'  (no_connect (at {x:g} {y:g}) (uuid {U()}))')
    angle = {'right': 0, 'up': 90, 'left': 180, 'down': 270}
    for net, x, y, d in cv.labels:
        a = angle[d]
        just = 'left' if a in (0, 90) else 'right'
        if True:
            items.append(f'''  (global_label "{net}" (shape bidirectional) (at {x:g} {y:g} {a}) (fields_autoplaced)
    (effects (font (size 1.27 1.27)) (justify {just}))
    (uuid {U()})
    (property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {x:g} {y:g} 0)
      (effects (font (size 1.27 1.27)) hide)
    )
  )''')
        else:
            items.append(f'''  (label "{net}" (at {x:g} {y:g} {a}) (fields_autoplaced)
    (effects (font (size 1.27 1.27)) (justify {just} bottom))
    (uuid {U()})
  )''')
    for t, x, y, size, bold in cv.texts:
        b = ' (thickness 0.4) bold' if bold else ''
        t = t.replace('"', "'")
        items.append(f'  (text "{t}" (at {x:g} {y:g} 0)\n    (effects (font (size {size} {size}){b}) (justify left bottom))\n    (uuid {U()})\n  )')
    for x1, y1, x2, y2 in cv.rects:
        items.append(f'  (rectangle (start {x1:g} {y1:g}) (end {x2:g} {y2:g})\n'
                     f'    (stroke (width 0.2) (type dash) (color 120 120 120 1))\n    (fill (type none))\n    (uuid {U()})\n  )')
    libs = '\n'.join(lib_symbol(l, proj.custom) for l in sorted(used))
    libs = '\n'.join('  ' + ln for ln in libs.split('\n'))
    txt = f'''(kicad_sch (version 20230121) (generator eeschema)
  (uuid {s.uuid})
  (paper "{cv.paper}")
{title_block(s.title, rev, date)}
  (lib_symbols
{libs}
  )
{chr(10).join(items)}
)
'''
    open(os.path.join(outdir, s.fname), 'w').write(txt)
    return segs, juncs
