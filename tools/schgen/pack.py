"""Block packer: sizes each functional block around its contents and tiles the
blocks on the page with one margin to the frame, one gap between blocks and one
padding inside every block. Keeps everything clear of the title block.

A sheet's arrangement is a tree given in layout.py (fn.tree):
    ('row', [..]) / ('col', [..]) with leaves = block index, or 'TB' for the
    corner reserved for the title block.
"""
import math, textwrap
from wgen import field_pos, _rot, r4, PAPERS
from kgen import bbox, body_bbox

G = 2.54
FRAME = 12.0     # inner edge of the drawing frame (10 mm border + 2 mm zone strip)
MARGIN = 5.0     # frame to outer block edges
GAP = 5.0        # block to block, and block to title block
PAD = 6.0        # block edge to anything inside it
TOP = 3.0        # block header (title, notes) to the contents
TB_W, TB_H = 108.0, 32.0     # KiCad default title block, measured from the frame corner
CW = 1.22        # reference/value/label character pitch at 1.27 mm text
NOTE_CW, NOTE_H, NOTE_PITCH = 1.05, 1.27, 2.5
TITLE_CW, TITLE_H = 1.62, 1.8


def area(paper):
    W, H = PAPERS[paper]
    return FRAME + MARGIN, FRAME + MARGIN, W - FRAME - MARGIN, H - FRAME - MARGIN

def tb_zone(paper):
    W, H = PAPERS[paper]
    return W - FRAME - TB_W, H - FRAME - TB_H, W - FRAME, H - FRAME


class BB:
    def __init__(self): self.x0 = self.y0 = 1e9; self.x1 = self.y1 = -1e9
    def add(self, x0, y0, x1, y1):
        self.x0 = min(self.x0, x0, x1); self.x1 = max(self.x1, x0, x1)
        self.y0 = min(self.y0, y0, y1); self.y1 = max(self.y1, y0, y1)
    def text(self, cx, cy, s, cw=CW):
        self.add(cx - len(s) * cw / 2, cy - 1.0, cx + len(s) * cw / 2, cy + 1.0)


def extents(cv):
    """Rectangles (kind, name, x0, y0, x1, y1) of everything in each block."""
    out = {i: [] for i in range(len(cv.blocks))}
    def add(blk, kind, name, x0, y0, x1, y1):
        out[blk].append((kind, name, min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))
    for ref, pl in cv.placed.items():
        b = BB()
        bx0, bx1, by0, by1 = bbox(pl.sym)
        for bx in (bx0, bx1):
            for by in (by0, by1):
                dx, dy = _rot((-bx if pl.mirror else bx), -by, pl.rot)
                b.add(pl.x + dx, pl.y + dy, pl.x + dx, pl.y + dy)
        for q in pl.pins.values():
            if not q['hidden']: b.add(q['wx'], q['wy'], q['wx'], q['wy'])
        add(pl.block, 'body', ref, b.x0, b.y0, b.x1, b.y1)
        rx, ry, vx, vy, _ = field_pos(pl)
        t = BB(); t.text(rx, ry, ref); add(pl.block, 'text', ref, t.x0, t.y0, t.x1, t.y1)
        if not getattr(pl, 'hide_value', False):
            t = BB(); t.text(vx, vy, pl.part.value); add(pl.block, 'text', ref + ' value', t.x0, t.y0, t.x1, t.y1)
    for (x1, y1, x2, y2), blk in zip(cv.wires, cv.tags['wires']):
        add(blk, 'wire', '', x1, y1, x2, y2)
    for (net, x, y, d), blk in zip(cv.labels, cv.tags['labels']):
        L = len(net) * CW + 5.5
        dx, dy = {'right': (1, 0), 'left': (-1, 0), 'up': (0, -1), 'down': (0, 1)}[d]
        if dx: add(blk, 'label', net, x, y - 1.6, x + dx * L, y + 1.6)
        else: add(blk, 'label', net, x - 1.6, y, x + 1.6, y + dy * L)
    for (net, x, y, prot, d), blk in zip(cv.pwr, cv.tags['pwr']):
        half = len(net) * CW / 2
        if net == 'GND': half = 1.6
        if d == 'up': add(blk, 'power', net, x - max(half, 1.6), y - 5.2, x + max(half, 1.6), y)
        elif d == 'down': add(blk, 'power', net, x - max(half, 1.6), y, x + max(half, 1.6), y + (3.0 if net == 'GND' else 5.6))
        elif d == 'left': add(blk, 'power', net, x - 3.6 - 2 * half, y - 1.6, x, y + 1.6)
        else: add(blk, 'power', net, x, y - 1.6, x + 3.6 + 2 * half, y + 1.6)
    for (x, y), blk in zip(cv.ncs, cv.tags['ncs']):
        add(blk, 'nc', '', x - 0.8, y - 0.8, x + 0.8, y + 0.8)
    for (l, x, y), blk in zip(cv.extra_syms, cv.tags['extra_syms']):
        add(blk, 'flag', '', x - 1.5, y - 2.8, x + 1.5, y)
    for (s, x, y, size, bold), blk in zip(cv.texts, cv.tags['texts']):
        if blk is None: continue
        add(blk, 'note', s, x, y - size * 1.3, x + len(s) * size * 0.85, y)
    return out


def wrap(s, width, cw):
    n = max(12, int(width / cw))
    lines = []
    for para in s.split('\n'):
        lines += textwrap.wrap(para, n) or ['']
    return lines

def header(blk, w):
    """(title lines, note lines, header height) for block width w."""
    tl = wrap(blk['title'], w - 2 * PAD + 6, TITLE_CW)
    nl = wrap(blk['note'], w - 2 * PAD + 6, NOTE_CW) if blk['note'] else []
    h = 2.2 + len(tl) * 3.2 + (0.8 + len(nl) * NOTE_PITCH if nl else 0)
    return tl, nl, h


class Leaf:
    fixed_w = fixed_h = False
    def __init__(self, cv, i, ext):
        self.i, self.blk = i, cv.blocks[i]
        e = ext[i]
        self.empty = not e          # a notes-only block
        if self.empty:
            self.w = self.blk.get('w') or 150.0
            self.h = header(self.blk, self.w)[2] + 2.0
            return
        self.cx0, self.cy0 = min(r[2] for r in e), min(r[3] for r in e)
        self.cx1, self.cy1 = max(r[4] for r in e), max(r[5] for r in e)
        # slack of one grid step: the contents move in whole grid steps
        self.w = max(self.cx1 - self.cx0 + 2 * PAD + G, 60.0)
        self.h = self.cy1 - self.cy0 + PAD + G + header(self.blk, self.w)[2] + TOP

class TB:
    fixed_w = fixed_h = True
    w, h = TB_W - MARGIN, TB_H - MARGIN

class Node:
    def __init__(self, kind, kids):
        self.kind, self.kids = kind, kids
        if kind == 'row':
            self.w = sum(k.w for k in kids) + GAP * (len(kids) - 1); self.h = max(k.h for k in kids)
        else:
            self.w = max(k.w for k in kids); self.h = sum(k.h for k in kids) + GAP * (len(kids) - 1)
        tb = any(isinstance(k, TB) for k in kids)
        self.fixed_w = kind == 'col' and tb     # widening would leave a hole beside the title block
        self.fixed_h = kind == 'row' and tb     # growing taller would leave a hole above it


def build(cv, tree, ext):
    if tree == 'TB': return TB()
    if isinstance(tree, int): return Leaf(cv, tree, ext)
    return Node(tree[0], [build(cv, t, ext) for t in tree[1]])

def assign(n, x, y, w, h, rects):
    n.rect = (x, y, x + w, y + h)
    if isinstance(n, Leaf): rects[n.i] = n
    if not isinstance(n, Node): return
    horiz = n.kind == 'row'
    nat = [(k.w if horiz else k.h) for k in n.kids]
    flex = [0 if (k.fixed_w if horiz else k.fixed_h) else v for k, v in zip(n.kids, nat)]
    extra = (w if horiz else h) - sum(nat) - GAP * (len(n.kids) - 1)
    tot = sum(flex) or 1
    pos = x if horiz else y
    for k, v, f in zip(n.kids, nat, flex):
        size = v + extra * f / tot
        if horiz: assign(k, pos, y, size, h, rects)
        else: assign(k, x, pos, w, size, rects)
        pos += size + GAP


def pack(cv, tree):
    """Position every block; move its contents; emit outlines, titles and notes. Returns problems."""
    problems = []
    name = cv.sheet.name
    ext = extents(cv)
    untagged = [k for k, t in cv.tags.items() if None in t] + [r for r, p in cv.placed.items() if p.block is None]
    if untagged: return [f'{name}: items drawn outside any block: {untagged}']
    root = build(cv, tree, ext)
    ax0, ay0, ax1, ay1 = area(cv.paper)
    if root.w > ax1 - ax0 + 0.01 or root.h > ay1 - ay0 + 0.01:
        problems.append(f'{name}: blocks need {root.w:.0f} x {root.h:.0f} mm, page has {ax1-ax0:.0f} x {ay1-ay0:.0f}')
    leaves = {}
    assign(root, ax0, ay0, max(ax1 - ax0, root.w), max(ay1 - ay0, root.h), leaves)
    if set(leaves) != set(range(len(cv.blocks))):
        problems.append(f'{name}: tree does not list every block exactly once')
    moves = {}
    for i, lf in leaves.items():
        x0, y0, x1, y1 = lf.rect
        tl, nl, hh = header(lf.blk, x1 - x0)
        if lf.empty: lf.cx0 = lf.cx1 = lf.cy0 = lf.cy1 = 0
        # centre the contents in the space under the header, in whole grid steps
        dx = round(((x0 + x1) / 2 - (lf.cx0 + lf.cx1) / 2) / G) * G
        dy = round(((y0 + hh + TOP + y1 - PAD) / 2 - (lf.cy0 + lf.cy1) / 2) / G) * G
        moves[i] = (dx, dy)
        cv.rects.append((r4(x0), r4(y0), r4(x1), r4(y1)))
        ty = y0 + 4.6
        for ln in tl:
            cv.texts.append((ln, r4(x0 + 3), r4(ty), TITLE_H, True)); cv.tags['texts'].append(None); ty += 3.2
        ty += 0.4
        for ln in nl:
            cv.texts.append((ln, r4(x0 + 3), r4(ty), NOTE_H, False)); cv.tags['texts'].append(None); ty += NOTE_PITCH
        if lf.empty:
            if ty - NOTE_PITCH + 1.5 > y1: problems.append(f'{name}: notes do not fit in "{lf.blk["title"]}"')
            continue
        # clearance of the contents
        c = (lf.cx0 + dx - x0, x1 - lf.cx1 - dx, lf.cy0 + dy - (y0 + hh), y1 - lf.cy1 - dy)
        if min(c[:2] + c[3:]) < PAD - G / 2 - 0.01 or c[2] < TOP - G / 2 - 0.01:
            problems.append(f'{name}: "{lf.blk["title"][:30]}" contents too close to its edge {tuple(round(v, 1) for v in c)}')
    # move
    def mv(blk, x, y):
        dx, dy = moves[blk]
        return r4(x + dx), r4(y + dy)
    for pl in cv.placed.values():
        dx, dy = moves[pl.block]
        pl.x, pl.y = r4(pl.x + dx), r4(pl.y + dy)
        for q in pl.pins.values():
            q['wx'], q['wy'] = r4(q['wx'] + dx), r4(q['wy'] + dy)
        if pl.ref_at: pl.ref_at = (pl.ref_at[0] + dx, pl.ref_at[1] + dy)
        if pl.val_at: pl.val_at = (pl.val_at[0] + dx, pl.val_at[1] + dy)
    T = cv.tags
    cv.wires = [mv(b, w[0], w[1]) + mv(b, w[2], w[3]) for w, b in zip(cv.wires, T['wires'])]
    cv.labels = [(l[0],) + mv(b, l[1], l[2]) + (l[3],) for l, b in zip(cv.labels, T['labels'])]
    cv.pwr = [(p[0],) + mv(b, p[1], p[2]) + p[3:] for p, b in zip(cv.pwr, T['pwr'])]
    cv.ncs = [mv(b, *p) for p, b in zip(cv.ncs, T['ncs'])]
    cv.extra_syms = [(e[0],) + mv(b, e[1], e[2]) for e, b in zip(cv.extra_syms, T['extra_syms'])]
    cv.texts = [t if b is None else (t[0],) + mv(b, t[1], t[2]) + t[3:] for t, b in zip(cv.texts, T['texts'])]
    tbs = []
    def find(n):
        if isinstance(n, TB): tbs.append(n.rect)
        for k in getattr(n, 'kids', []): find(k)
    find(root)
    want = (tb_zone(cv.paper)[0], tb_zone(cv.paper)[1], ax1, ay1)
    if len(tbs) != 1 or max(abs(a - b) for a, b in zip(tbs[0], want)) > 1.0:
        problems.append(f'{name}: title block corner is not reserved exactly: {tbs} want {want}')
    # checks: blocks against the frame, the title block and each other
    tz = tb_zone(cv.paper)
    rs = [(lf.blk['title'][:30], lf.rect) for lf in leaves.values()]
    for t, r in rs:
        if r[0] < ax0 - 0.01 or r[1] < ay0 - 0.01 or r[2] > ax1 + 0.01 or r[3] > ay1 + 0.01:
            problems.append(f'{name}: "{t}" is outside the page margin')
        if r[2] > tz[0] - GAP + 0.01 and r[3] > tz[1] - GAP + 0.01:
            problems.append(f'{name}: "{t}" is too close to the title block')
    for a in range(len(rs)):
        for b in range(a + 1, len(rs)):
            (ta, ra), (tb, rb) = rs[a], rs[b]
            if ra[0] < rb[2] + GAP - 0.01 and rb[0] < ra[2] + GAP - 0.01 and ra[1] < rb[3] + GAP - 0.01 and rb[1] < ra[3] + GAP - 0.01:
                problems.append(f'{name}: "{ta}" and "{tb}" are closer than the block gap')
    return problems


DV = {'right': (1, 0), 'left': (-1, 0), 'up': (0, -1), 'down': (0, 1)}
TCW = 1.27       # measured character pitch of 1.27 mm text, for overlap checks


def pin_rule(cv, segs):
    """Every pin, power symbol and flag gets at least one grid square of straight wire
    before any junction, bend or other part. No part touches another part directly.
    No four-way junctions."""
    out = []
    name = cv.sheet.name
    adj = {}
    for a, b in segs:
        adj.setdefault(a, []).append(b); adj.setdefault(b, []).append(a)
    pts = []     # (what, point, outward direction)
    for ref, pl in cv.placed.items():
        seen = set()
        for num, q in pl.pins.items():
            if q['hidden']: continue
            pt = (q['wx'], q['wy'])
            if pt in seen: continue
            seen.add(pt)
            pts.append((f'{ref} pin {num}', pt, tuple(q['out'])))
    for net, x, y, prot, d in cv.pwr:
        pts.append((f'{net} symbol', (x, y), (-DV[d][0], -DV[d][1])))
    for l, x, y in cv.extra_syms:
        pts.append(('power flag', (x, y), (0, 1)))
    count = {}
    for w, pt, o in pts: count.setdefault(pt, []).append(w)
    ncs = set(cv.ncs)
    labels = {(l[1], l[2]) for l in cv.labels}
    for w, pt, o in pts:
        if len(count[pt]) > 1:
            oth = list(count[pt]); oth.remove(w)
            out.append(f'{name}: {w} touches {oth[0]} with no wire between at {pt}'); continue
        nb = adj.get(pt, [])
        if not nb:
            if pt not in ncs and pt not in labels and 'flag' not in w: out.append(f'{name}: {w} is not connected')
            elif pt in labels: out.append(f'{name}: {w} has a label directly on it')
            continue
        if len(nb) > 1:
            out.append(f'{name}: {w} sits directly on a junction or a crossing wire at {pt}'); continue
        # walk straight along the pin direction
        cur, run = pt, 0.0
        nxt = nb[0]
        d = (round((nxt[0] - cur[0]), 3), round((nxt[1] - cur[1]), 3))
        L = abs(d[0]) + abs(d[1])
        dirn = (round(d[0] / L), round(d[1] / L))
        if dirn != o:
            out.append(f'{name}: {w} has a wire leaving sideways at {pt}'); continue
        while True:
            run += L
            cur_prev, cur = cur, nxt
            if run >= G - 0.01: break
            nn = [n for n in adj.get(cur, []) if n != cur_prev]
            if len(nn) != 1 or cur in count or cur in labels: break
            nxt = nn[0]
            d = (nxt[0] - cur[0], nxt[1] - cur[1]); L = abs(d[0]) + abs(d[1])
            if (round(d[0] / L), round(d[1] / L)) != dirn: break
        if run < G - 0.01:
            out.append(f'{name}: {w} has less than one grid square of straight wire at {pt}')
    for pt, nb in adj.items():
        if len(nb) + len(count.get(pt, [])) >= 4:
            out.append(f'{name}: four-way junction at {pt}')
    return out


def overlaps(cv, segs):
    """Anything drawn on top of anything else: text on wires, text on parts, parts on parts, wires through parts."""
    name = cv.sheet.name
    items = []      # (kind, name, owner, x0, y0, x1, y1)
    def add(kind, nm, owner, x0, y0, x1, y1):
        items.append((kind, nm, owner, min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))
    for ref, pl in cv.placed.items():
        bx0, bx1, by0, by1 = body_bbox(pl.sym)
        cs = [_rot((-bx if pl.mirror else bx), -by, pl.rot) for bx in (bx0, bx1) for by in (by0, by1)]
        x0, x1 = pl.x + min(c[0] for c in cs), pl.x + max(c[0] for c in cs)
        y0, y1 = pl.y + min(c[1] for c in cs), pl.y + max(c[1] for c in cs)
        vis = [q for q in pl.pins.values() if not q['hidden']]
        if len(vis) == 2:     # the body lies between the two pin ends
            (ax, ay), (bx, by) = [(q['wx'], q['wy']) for q in vis]
            if abs(ax - bx) < 0.01: y0, y1 = max(y0, min(ay, by) + 0.8), min(y1, max(ay, by) - 0.8)
            elif abs(ay - by) < 0.01: x0, x1 = max(x0, min(ax, bx) + 0.8), min(x1, max(ax, bx) - 0.8)
        add('part', ref, ref, x0 + 0.25, y0 + 0.25, x1 - 0.25, y1 - 0.25)
        rx, ry, vx, vy, _ = field_pos(pl)
        add('text', ref + ' reference', ref, rx - len(ref) * TCW / 2, ry - 0.85, rx + len(ref) * TCW / 2, ry + 0.85)
        if not getattr(pl, 'hide_value', False):
            v = pl.part.value
            add('text', ref + ' value', ref, vx - len(v) * TCW / 2, vy - 0.85, vx + len(v) * TCW / 2, vy + 0.85)
    for net, x, y, d in cv.labels:
        L = len(net) * TCW + 5.0
        dx, dy = DV[d]
        if dx: add('label', net, None, x + dx * 0.3, y - 1.3, x + dx * L, y + 1.3)
        else: add('label', net, None, x - 1.3, y + dy * 0.3, x + 1.3, y + dy * L)
    for net, x, y, prot, d in cv.pwr:
        dx, dy = DV[d]
        h = len(net) * TCW / 2
        if dx: add('part', net + ' symbol', None, x + dx * 0.3, y - 1.2, x + dx * 2.4, y + 1.2)
        else: add('part', net + ' symbol', None, x - 1.2, y + dy * 0.3, x + 1.2, y + dy * 2.4)
        if net != 'GND':
            if d == 'up': add('text', net + ' name', None, x - h, y - 4.6, x + h, y - 2.9)
            elif d == 'down': add('text', net + ' name', None, x - h, y + 3.4, x + h, y + 5.2)
            elif d == 'left': add('text', net + ' name', None, x - 3.3 - 2 * h, y - 0.85, x - 3.0, y + 0.85)
            else: add('text', net + ' name', None, x + 3.0, y - 0.85, x + 3.3 + 2 * h, y + 0.85)
    for l, x, y in cv.extra_syms:
        add('part', 'power flag', None, x - 1.2, y - 2.4, x + 1.2, y - 0.3)
    for (a, b) in segs:
        add('wire', '', None, a[0], a[1], b[0], b[1])
    out = set()
    n = len(items)
    for i in range(n):
        A = items[i]
        for j in range(i + 1, n):
            B = items[j]
            if A[0] == B[0] == 'wire': continue
            ox = min(A[5], B[5]) - max(A[3], B[3]); oy = min(A[6], B[6]) - max(A[4], B[4])
            if 'wire' in (A[0], B[0]):
                if ox < -0.01 or oy < -0.01: continue
                W, O = (A, B) if A[0] == 'wire' else (B, A)
                # a wire may end on the edge of a part or label; it may not run through it
                horiz = abs(W[4] - W[6]) < 0.01
                if horiz and not (O[4] + 0.05 < W[4] < O[6] - 0.05 and ox > 0.3): continue
                if not horiz and not (O[3] + 0.05 < W[3] < O[5] - 0.05 and oy > 0.3): continue
                out.add(f'{name}: a wire runs through {O[0]} {O[1]} near ({(max(A[3], B[3]) + min(A[5], B[5])) / 2:.0f}, {(max(A[4], B[4]) + min(A[6], B[6])) / 2:.0f})')
                continue
            if ox <= 0.15 or oy <= 0.15: continue
            if A[2] and A[2] == B[2]: continue
            out.add(f'{name}: {A[0]} {A[1]} overlaps {B[0]} {B[1]}')
    return sorted(out)
