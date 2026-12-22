#!/usr/bin/env python3
"""Build hardware/comm-bridge.kicad_pcb from the schematic netlist and plan.py.

Usage: python3 build.py <netlist.net> <out.kicad_pcb> [footprint library dir]

Stage 1 (this script): outline, footprints with nets, placement.
Fixed parts and RF chains come from plan.py. Every other part is placed
next to the pads it connects to, without overlaps.
"""
import re
import math
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import netlist
import plan

MM = pcbnew.FromMM
FPDIR = '/usr/share/kicad/footprints'
POWER_FANOUT = 8          # nets with more pads than this are treated as rails


def kxy(x, y):
    """Board coordinates (y up) to KiCad page coordinates."""
    return pcbnew.VECTOR2I(MM(plan.PAGE_X + x), MM(plan.PAGE_Y + plan.BOARD_H - y))


def bxy(v):
    return (pcbnew.ToMM(v.x) - plan.PAGE_X, plan.PAGE_Y + plan.BOARD_H - pcbnew.ToMM(v.y))


class Part:
    def __init__(self, comp, fp):
        self.c, self.fp = comp, fp
        self.ref = comp.ref
        self.placed = False
        self.geo = {}          # rotation -> (pads {num: [(dx, dy)]}, bbox (x0, y0, x1, y1)) relative to origin

    def geometry(self, rot):
        if rot not in self.geo:
            fp = self.fp
            keep = (fp.GetPosition(), fp.GetOrientationDegrees())
            fp.SetPosition(kxy(0, 0))
            fp.SetOrientationDegrees(rot)
            pads = {}
            for p in fp.Pads():
                pads.setdefault(p.GetNumber(), []).append(bxy(p.GetPosition()))
            cy = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd)
            bb = cy.BBox() if cy.OutlineCount() else fp.GetBoundingBox(False, False)
            x0, y1 = bxy(pcbnew.VECTOR2I(bb.GetLeft(), bb.GetTop()))
            x1, y0 = bxy(pcbnew.VECTOR2I(bb.GetRight(), bb.GetBottom()))
            self.geo[rot] = (pads, (x0, y0, x1, y1))
            fp.SetPosition(keep[0])
            fp.SetOrientationDegrees(keep[1])
        return self.geo[rot]

    def put(self, x, y, rot):
        self.fp.SetPosition(kxy(x, y))
        self.fp.SetOrientationDegrees(rot)
        self.x, self.y, self.rot = x, y, rot
        self.placed = True

    def pad_xy(self, num):
        pads, _ = self.geometry(self.rot)
        dx, dy = pads[num][0]
        return (self.x + dx, self.y + dy)

    def all_pads(self):
        pads, _ = self.geometry(self.rot)
        return [(n, self.x + dx, self.y + dy) for n, lst in pads.items() for dx, dy in lst]

    def box(self, grow=0.0):
        _, (x0, y0, x1, y1) = self.geometry(self.rot)
        return (self.x + x0 - grow, self.y + y0 - grow, self.x + x1 + grow, self.y + y1 + grow)


def overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def inside(a, r):
    return a[0] >= r[0] and a[1] >= r[1] and a[2] <= r[2] and a[3] <= r[3]


def fanout(board, log):
    """Via plus a short track from every SMD pad on a plane net to its plane."""
    board.BuildConnectivity()
    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    LAYERS = {'F.Cu': pcbnew.F_Cu, 'In1.Cu': pcbnew.In1_Cu, 'In2.Cu': pcbnew.In2_Cu, 'B.Cu': pcbnew.B_Cu}
    netinfo = {n.GetNetname(): n for n in board.GetNetsByName().values()} if False else None
    def netcode(name):
        return board.FindNet(name).GetNetCode()
    def track(net, a, b_, width):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(kxy(*a)); t.SetEnd(kxy(*b_)); t.SetWidth(MM(width)); t.SetLayer(pcbnew.F_Cu)
        t.SetNetCode(netcode(net)); board.Add(t)
    VR, CL = 0.3, 0.2
    obst = []
    fps = {f.GetReference(): f for f in board.GetFootprints()}
    for f in fps.values():
        for pad in f.Pads():
            bb = pad.GetBoundingBox()
            x, y = bxy(pad.GetPosition())
            obst.append((x, y, pcbnew.ToMM(bb.GetWidth()) / 2, pcbnew.ToMM(bb.GetHeight()) / 2, pad.GetNetname(),
                         pad.IsOnLayer(pcbnew.F_Cu), pad.IsOnLayer(pcbnew.B_Cu)))
    segs = []
    vias = []
    for t in board.GetTracks():
        if t.GetClass() == 'PCB_VIA':
            vias.append((*bxy(t.GetPosition()), pcbnew.ToMM(t.GetWidth()) / 2, t.GetNetname()))
        else:
            segs.append((bxy(t.GetStart()), bxy(t.GetEnd()), pcbnew.ToMM(t.GetWidth()) / 2, t.GetNetname(), t.GetLayer()))
    def seg_dist(px, py, a, b_):
        ax, ay = a; bx_, by = b_
        dx, dy = bx_ - ax, by - ay
        L = dx * dx + dy * dy
        t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
        return math.hypot(px - (ax + t * dx), py - (ay + t * dy))
    def box_seg_clear(a, b_, hw, bx0, by0, bx1, by1):
        # sample the segment; good enough for short fan-out stubs
        n = max(2, int(math.hypot(b_[0] - a[0], b_[1] - a[1]) / 0.05))
        for i in range(n + 1):
            x = a[0] + (b_[0] - a[0]) * i / n; y = a[1] + (b_[1] - a[1]) * i / n
            dx = max(bx0 - x, 0, x - bx1); dy = max(by0 - y, 0, y - by1)
            if math.hypot(dx, dy) < hw:
                return False
        return True
    def via_ok(x, y, net, plane_layer):
        if not (0.8 < x < plan.BOARD_W - 0.8 and 0.8 < y < plan.BOARD_H - 0.8):
            return False
        k = plan.ANT_KEEPOUT
        if k[0] - 0.5 < x < k[2] + 0.5 and k[1] - 0.5 < y < k[3] + 0.5:
            return False
        for ox, oy, hw, hh, n, f, b_ in obst:
            if n == net:
                continue
            if abs(x - ox) < hw + VR + CL and abs(y - oy) < hh + VR + CL:
                return False
        for a, b_, hw, n, lyr in segs:
            if n != net and seg_dist(x, y, a, b_) < hw + VR + CL:
                return False
        for vx, vy, vr, n in vias:
            if math.hypot(x - vx, y - vy) < vr + VR + (0.25 if n == net else CL):
                return False
        # the plane at this point must belong to this net
        pos = kxy(x, y)
        lyr = LAYERS[plane_layer]
        for z in board.Zones():
            if not z.GetIsRuleArea() and z.IsOnLayer(lyr) and z.GetNetname() == net and z.HitTestFilledArea(lyr, pos, MM(0.35)):
                return True
        return False
    keepouts = []
    for f in board.GetFootprints():
        for z in f.Zones():
            if z.GetIsRuleArea() and z.GetDoNotAllowTracks() and z.IsOnLayer(pcbnew.F_Cu):
                keepouts.append(z)
    def in_keepout(x, y):
        pos = kxy(x, y)
        return any(z.Outline().Contains(pos) for z in keepouts)
    def stub_ok(a, b_, hw, net):
        for t in range(0, 6):
            if in_keepout(a[0] + (b_[0] - a[0]) * t / 5, a[1] + (b_[1] - a[1]) * t / 5):
                return False
        for ox, oy, ohw, ohh, n, f, bb in obst:
            if n == net or not f:
                continue
            if not box_seg_clear(a, b_, hw + CL, ox - ohw, oy - ohh, ox + ohw, oy + ohh):
                return False
        for sa, sb, shw, n, lyr in segs:
            if n == net or lyr != pcbnew.F_Cu:
                continue
            for t in range(0, 11):
                x = a[0] + (b_[0] - a[0]) * t / 10; y = a[1] + (b_[1] - a[1]) * t / 10
                if seg_dist(x, y, sa, sb) < shw + hw + CL:
                    return False
        return True
    def add_via(x, y, net):
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(kxy(x, y)); v.SetDrill(MM(0.3)); v.SetWidth(MM(0.6))
        v.SetNetCode(netcode(net))
        board.Add(v); vias.append((x, y, 0.3, net))
    done, failed = 0, []
    # exposed-pad via arrays
    for ref, (padn, nx, ny, pitch) in plan.EP_VIAS.items():
        if ref not in fps:
            continue
        epads = [pd for pd in fps[ref].Pads() if pd.GetNumber() == padn]
        if not epads:
            continue
        net = epads[0].GetNetname()
        cx, cy = bxy(epads[0].GetPosition())
        for i in range(nx):
            for j in range(ny):
                v = pcbnew.PCB_VIA(board)
                v.SetPosition(kxy(cx + (i - (nx - 1) / 2) * pitch, cy + (j - (ny - 1) / 2) * pitch))
                v.SetDrill(MM(0.3)); v.SetWidth(MM(0.6)); v.SetNetCode(netcode(net)); v.SetLocked(True)
                board.Add(v)
    ep_pads = {(r, v[0]) for r, v in plan.EP_VIAS.items()}
    for ref, f in fps.items():
        if f.IsFlipped() or bxy(f.GetPosition())[0] > plan.BOARD_W or ref in plan.NO_FANOUT:
            continue
        pcx, pcy = bxy(f.GetPosition())
        for pad in f.Pads():
            net = pad.GetNetname()
            if net not in plan.FANOUT or pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            if (ref, pad.GetNumber()) in ep_pads or ref in plan.THERMAL_VIAS:
                continue
            if any(q.GetNumber() == pad.GetNumber() and q.GetAttribute() == pcbnew.PAD_ATTRIB_PTH for q in f.Pads()):
                continue        # exposed pad that already has vias in the footprint
            if not pad.IsOnLayer(pcbnew.F_Cu):
                continue
            layer, w = plan.FANOUT[net]
            x, y = bxy(pad.GetPosition())
            bb = pad.GetBoundingBox()
            hw, hh = pcbnew.ToMM(bb.GetWidth()) / 2, pcbnew.ToMM(bb.GetHeight()) / 2
            # try directions, outward from the part centre first
            ox, oy = x - pcx, y - pcy
            dirs = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
            dirs.sort(key=lambda d: -(d[0] * ox + d[1] * oy) / math.hypot(*d))
            placed = False
            for dist in (0.55, 0.8, 1.1, 1.5):
                for dx, dy in dirs:
                    n = math.hypot(dx, dy)
                    vx = x + dx / n * (hw + dist) if dx else x
                    vy = y + dy / n * (hh + dist) if dy else y
                    if dx and dy:
                        vx = x + dx * (hw + dist * 0.7); vy = y + dy * (hh + dist * 0.7)
                    if via_ok(vx, vy, net, layer) and stub_ok((x, y), (vx, vy), w / 2, net):
                        add_via(vx, vy, net)
                        track(net, (x, y), (vx, vy), w)
                        segs.append(((x, y), (vx, vy), w / 2, net, pcbnew.F_Cu))
                        placed = True; done += 1
                        break
                if placed:
                    break
            if not placed:
                failed.append(f'{ref}.{pad.GetNumber()}')
    log.append(f'fanout: {done} pads to planes, {len(failed)} left for the router: {" ".join(failed[:40])}')



def apply_fab_rules(pro_json):
    """Write plan.FAB_RULES into a project file's board constraints."""
    ds = pro_json.setdefault('board', {}).setdefault('design_settings', {})
    ds.setdefault('rules', {}).update(plan.FAB_RULES)
    ds['solder_mask_min_width'] = plan.SOLDER_MASK_MIN_WIDTH
    return pro_json


class Builder:
    def __init__(self, netfile):
        self.comps, self.nets = netlist.load(netfile)
        self.board = pcbnew.BOARD()
        self.parts = {}
        self.netinfo = {}
        self.boxes = []        # (box, side, ref) of placed parts
        self.claims = {}       # (ref, pad) -> number of parts already parked on it
        self.log = []
        self.with_coupon = False
        self.stubs = []      # coupon connectors are added with the coupon outline

    # ------------------------------------------------------------ board
    def setup(self):
        b = self.board
        b.SetCopperLayerCount(4)
        b.SetLayerName(pcbnew.In1_Cu, 'L2.GND')
        b.SetLayerName(pcbnew.In2_Cu, 'L3.PWR')
        for name in self.nets:
            ni = pcbnew.NETINFO_ITEM(b, name)
            b.Add(ni)
            self.netinfo[name] = ni
        ds = b.GetDesignSettings()
        ds.SetAuxOrigin(kxy(0, 0))
        ds.SetGridOrigin(kxy(0, 0))

    def outline(self):
        w, h, r = plan.BOARD_W, plan.BOARD_H, plan.CORNER_R
        def seg(a, b_):
            s = pcbnew.PCB_SHAPE(self.board)
            s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetLayer(pcbnew.Edge_Cuts)
            s.SetStart(kxy(*a)); s.SetEnd(kxy(*b_)); s.SetWidth(MM(0.1))
            self.board.Add(s)
        def arc(c, start, mid, end):
            s = pcbnew.PCB_SHAPE(self.board)
            s.SetShape(pcbnew.SHAPE_T_ARC)
            s.SetLayer(pcbnew.Edge_Cuts)
            s.SetArcGeometry(kxy(*start), kxy(*mid), kxy(*end)); s.SetWidth(MM(0.1))
            self.board.Add(s)
        k = r * (1 - math.sqrt(0.5))
        seg((r, 0), (w - r, 0)); seg((w, r), (w, h - r)); seg((w - r, h), (r, h)); seg((0, h - r), (0, r))
        arc(None, (w - r, 0), (w - k, k), (w, r))
        arc(None, (w, h - r), (w - k, h - k), (w - r, h))
        arc(None, (r, h), (k, h - k), (0, h - r))
        arc(None, (0, r), (k, k), (r, 0))

    def load_parts(self):
        for ref, c in sorted(self.comps.items()):
            if c.sheet == '/Coupon/' and not self.with_coupon:
                continue
            lib, name = plan.FP_OVERRIDE.get(ref, c.fp.split(':'))
            if ref in plan.FP_OVERRIDE:
                self.log.append(f'{ref}: footprint {c.fp} replaced by {lib}:{name} on the board; update the schematic field')
            fp = pcbnew.FootprintLoad(f'{FPDIR}/{lib}.pretty', name)
            if fp is None:
                raise SystemExit(f'{ref}: footprint not found: {c.fp}')
            fp.SetReference(ref)
            fp.SetValue(c.value)
            fp.SetFPID(pcbnew.LIB_ID(lib, name))
            fp.SetPath(pcbnew.KIID_PATH(c.path))
            for p in fp.Pads():
                n = c.pins.get(p.GetNumber())
                if n:
                    p.SetNet(self.netinfo[n])
            if c.dnp:
                fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
            self.board.Add(fp)
            self.parts[ref] = Part(c, fp)

    # ------------------------------------------------------------ helpers
    def net_of(self, ref, pad):
        return self.comps[ref].pins.get(pad)

    def is_rail(self, net):
        return net is not None and len(self.nets.get(net, ())) > POWER_FANOUT

    def commit(self, p):
        side = 'B' if p.fp.IsFlipped() else 'F'
        self.boxes.append((p.box(), side, p.ref))

    def place(self, ref, x, y, rot, side='F'):
        p = self.parts[ref]
        if side == 'B' and not p.fp.IsFlipped():
            p.fp.Flip(p.fp.GetPosition(), False)
            p.geo = {}
        p.put(x, y, rot)
        self.commit(p)

    def place_by_pad(self, ref, pad, target, rot):
        p = self.parts[ref]
        pads, _ = p.geometry(rot)
        dx, dy = pads[pad][0]
        self.place(ref, target[0] - dx, target[1] - dy, rot)

    # ------------------------------------------------------------ isolation
    def find_iso(self):
        """Nets and parts on the isolated side of U502 (pins 11-20)."""
        iso_nets = {self.net_of('U502', str(n)) for n in range(11, 21)} - {None}
        iso_parts, grew = set(), True
        while grew:
            grew = False
            for net in list(iso_nets):
                for ref, pad in self.nets[net]:
                    if ref == 'U502' or ref in iso_parts:
                        continue
                    iso_parts.add(ref); grew = True
                    for n in self.comps[ref].pins.values():
                        if n not in iso_nets and not n.startswith('unconnected'):
                            iso_nets.add(n)
        self.iso_nets, self.iso_parts = iso_nets, iso_parts
        bad = [n for n in iso_nets if n in ('GND', '+3V3', '+5V')]
        if bad:
            raise SystemExit(f'isolation barrier is bridged by a logic net: {bad}')

    # ------------------------------------------------------------ fixed parts
    def fixed(self):
        for ref, (x, y, rot, side) in plan.FIXED.items():
            if ref in self.parts:
                self.place(ref, x, y, rot, side)
            else:
                self.log.append(f'plan: {ref} is not in the netlist')
        x0, y0 = plan.POGO_START
        for i, ref in enumerate(plan.POGO):
            if ref in self.parts:
                n = plan.POGO_PER_ROW
                self.place(ref, x0 + (i % n) * plan.POGO_PITCH, y0 - (i // n) * plan.POGO_PITCH, 0, 'B')

    def chains(self):
        for ch in plan.CHAINS:
            x, y = ch['start']
            if isinstance(y, tuple):
                y = self.parts[y[1]].pad_xy(y[2])[1]
            d, net = ch['direction'], None
            refs = [it[1] for it in ch['parts']]
            if any(r not in self.parts for r in refs):
                self.log.append(f'chain skipped, parts missing: {[r for r in refs if r not in self.parts]}')
                continue
            node_x = x
            for i, item in enumerate(ch['parts']):
                kind, ref = item[0], item[1]
                on_pin = item[2] if len(item) > 2 else None
                pins = self.comps[ref].pins
                shared = kind.islower()
                if shared:
                    x_save, x = x, node_x
                    kind = kind.upper()
                else:
                    x_save = None
                if kind == 'P':
                    prev = self.parts[refs[i - 1]]
                    same = pins['1'] == self.comps[prev.ref].pins['1']
                    self.place(ref, prev.x, prev.y + plan.PARALLEL_SIDE * plan.PARALLEL_OFFSET, prev.rot if same else (prev.rot + 180) % 360)
                    for pn in ('1', '2'):
                        qn = pn if same else ('2' if pn == '1' else '1')
                        self.stubs.append((self.comps[prev.ref].pins[pn], prev.pad_xy(pn), self.parts[ref].pad_xy(qn)))
                    continue
                if kind == 'S':
                    if net is None:      # first part: incoming net is the one not shared with the next part
                        nxt = set(self.comps[refs[i + 1]].pins.values()) if i + 1 < len(refs) else set()
                        cand = [n for n in pins.values() if n not in nxt]
                        net = cand[0] if cand else pins['1']
                    pin_in = '1' if pins['1'] == net else '2'
                    if pins[pin_in] != net:
                        self.log.append(f'chain: {ref} does not connect to {net}')
                    rot = 0 if (pin_in == '1') == (d > 0) else 180
                    self.place_by_pad(ref, pin_in, (x, y), rot)
                    out = self.parts[ref].pad_xy('2' if pin_in == '1' else '1')
                    net = pins['2' if pin_in == '1' else '1']
                    x = out[0] + d * ch.get('gap', plan.CHAIN_GAP)
                    node_x = x
                else:
                    sig = [k for k, n in pins.items() if n != 'GND']
                    pin_sig = on_pin or (sig[0] if sig else '1')
                    if net is None:
                        net = pins[pin_sig]
                    elif pins[pin_sig] != net:
                        self.log.append(f'chain: shunt {ref} is on {pins[pin_sig]}, expected {net}')
                    up = kind == 'U'
                    rot = (90 if up else 270) if pin_sig == '1' else (270 if up else 90)
                    # a second shunt on a node is moved off the line, with a short stub, so the pads do not overlap
                    dy = (plan.SHARED_NODE_OFFSET if up else -plan.SHARED_NODE_OFFSET) if shared else 0.0
                    self.place_by_pad(ref, pin_sig, (x, y + dy), rot)
                    if dy:
                        self.stubs.append((net, (x, y), (x, y + dy)))
                    node_x = x
                    x = x_save if x_save is not None else x + d * ch.get('gap', plan.CHAIN_GAP)
        for sp in plan.SHARED_PAD:
            a, w = sp['part'], sp['with_part']
            if a not in self.parts or w not in self.parts:
                continue
            common = set(self.comps[a].pins.values()) & set(self.comps[w].pins.values())
            net = sorted(common)[0]
            pa = [k for k, n in self.comps[a].pins.items() if n == net][0]
            pw = [k for k, n in self.comps[w].pins.items() if n == net][0]
            up = sp['side'] == 'U'
            rot = (90 if up else 270) if pa == '1' else (270 if up else 90)
            self.place_by_pad(a, pa, self.parts[w].pad_xy(pw), rot)
            self.shared_ok = getattr(self, 'shared_ok', set()) | {(a, w), (w, a)}

    # ------------------------------------------------------------ automatic placement
    def targets(self, p):
        """Placed pads this part wants to be near: [(pad number, x, y, weight, claim key)]."""
        out = []
        for pad, net in p.c.pins.items():
            if net is None or net == 'GND' or net == 'ISO_GND' or net.startswith('unconnected'):
                continue
            rail = self.is_rail(net)
            best = None
            local = [r for r, _ in self.nets[net] if self.comps[r].sheet == p.c.sheet and r != p.ref]
            strict = rail and any(r.startswith(('U', 'J')) for r in local)
            for ref, pn in self.nets[net]:
                q = self.parts.get(ref)
                if q is None or q is p or not q.placed:
                    continue
                if rail and q.c.sheet != p.c.sheet:
                    continue
                if rail and (ref.startswith('TP') or (strict and not ref.startswith(('U', 'J')))):
                    continue
                same = 0 if q.c.sheet == p.c.sheet else 1
                for n, x, y in q.all_pads():
                    if n != pn:
                        continue
                    key = (ref, pn, round(x, 2), round(y, 2))
                    score = (self.claims.get(key, 0) if rail else 0, same, 0 if ref.startswith('U') else 1)
                    if best is None or score < best[0]:
                        best = (score, x, y, key)
            if best:
                out.append((pad, best[1], best[2], 0.6 if rail else 1.0, best[3]))
        return out

    def reserve_rf(self):
        self.reserved = list(plan.RESERVE)
        for width, pts in plan.RF_LINES:
            xy = []
            for q in pts:
                if q[0] == 'pad':
                    if q[1] not in self.parts or not self.parts[q[1]].placed:
                        xy = None; break
                    xy.append(self.parts[q[1]].pad_xy(q[2]))
                else:
                    xy.append(q)
            if not xy:
                continue
            m = width / 2 + 0.25
            for a, b_ in zip(xy, xy[1:]):
                self.reserved.append((min(a[0], b_[0]) - m, min(a[1], b_[1]) - m, max(a[0], b_[0]) + m, max(a[1], b_[1]) + m))
        for ref, ring in plan.ESCAPE_RING.items():
            if ref in self.parts and self.parts[ref].placed:
                self.reserved.append(self.parts[ref].box(ring))

    def allowed(self, p, box):
        for r in self.reserved:
            if overlap(box, r) and not (p.fp.IsFlipped()):
                return False
        if not inside(box, (0.8, 0.8, plan.BOARD_W - 0.8, plan.BOARD_H - 0.8)):
            return False
        if overlap(box, plan.ANT_KEEPOUT):
            return False
        if p.ref in self.iso_parts:
            if not inside(box, (plan.ISO_COPPER[0] + 0.6, plan.ISO_COPPER[1] + 0.3, plan.ISO_COPPER[2] - 0.6, plan.ISO_COPPER[3] - 0.3)):
                return False
        elif overlap(box, plan.ISO_CLEAR):
            return False
        side = 'B' if p.fp.IsFlipped() else 'F'
        for b, s, _ in self.boxes:
            if s == side and overlap(box, b):
                return False
        return True

    def auto_one(self, p, tg):
        grow = plan.CLEAR_HAND if p.c.dnp else plan.CLEAR_NORMAL
        cx = sum(t[1] * t[3] for t in tg) / sum(t[3] for t in tg)
        cy = sum(t[2] * t[3] for t in tg) / sum(t[3] for t in tg)
        best = None
        step = 0.25
        cx, cy = round(cx / step) * step, round(cy / step) * step
        for ring in range(0, 160):
            r = ring * step
            if best and r > best[0] + 1.0:
                break
            pts = [(0, 0)] if ring == 0 else \
                [(i, -ring) for i in range(-ring, ring + 1)] + [(i, ring) for i in range(-ring, ring + 1)] + \
                [(-ring, j) for j in range(-ring + 1, ring)] + [(ring, j) for j in range(-ring + 1, ring)]
            for i, j in pts:
                x, y = cx + i * step, cy + j * step
                for rot in (0, 90, 180, 270):
                    pads, (x0, y0, x1, y1) = p.geometry(rot)
                    cost = 0.0
                    for pad, tx, ty, w, _ in tg:
                        dx, dy = pads[pad][0]
                        cost += w * (abs(x + dx - tx) + abs(y + dy - ty))
                    if best and cost >= best[0]:
                        continue
                    box = (x + x0 - grow, y + y0 - grow, x + x1 + grow, y + y1 + grow)
                    if self.allowed(p, box):
                        best = (cost, x, y, rot)
        return best

    def auto(self):
        def prio(p):
            r, pins = p.ref, list(p.c.pins.values())
            decoupling = r.startswith('C') and any(n in ('GND', 'ISO_GND') for n in pins)
            return (0 if r.startswith(('Y', 'L')) else 1 if decoupling else 2 if not r.startswith('TP') else 3, r)
        todo = sorted((p for p in self.parts.values() if not p.placed and p.c.sheet != '/Coupon/'), key=prio)
        while todo:
            progress = False
            for p in list(todo):
                tg = self.targets(p)
                if not tg:
                    continue
                best = self.auto_one(p, tg)
                if best is None:
                    self.log.append(f'auto: no room for {p.ref}')
                    todo.remove(p)
                    continue
                _, x, y, rot = best
                p.put(x, y, rot)
                grow = plan.CLEAR_HAND if p.c.dnp else plan.CLEAR_NORMAL
                self.boxes.append((p.box(grow), 'B' if p.fp.IsFlipped() else 'F', p.ref))
                for t in tg:
                    self.claims[t[4]] = self.claims.get(t[4], 0) + 1
                todo.remove(p)
                progress = True
            if not progress:
                break
        for p in todo:
            self.log.append(f'auto: {p.ref} has no placed neighbour, left off the board')

    def park(self):
        """Parts not placed yet (coupon connectors, leftovers) wait to the right of the board."""
        i = 0
        for p in self.parts.values():
            if not p.placed:
                p.put(plan.BOARD_W + 12 + (i % 4) * 20, plan.BOARD_H - 8 - (i // 4) * 14, 0)
                i += 1

    def fix_pads(self):
        """Library pads that miss the fab's minimum ring."""
        for ref, num, w, h in plan.PAD_RESIZE:
            if ref in self.parts:
                for pad in self.parts[ref].fp.Pads():
                    if pad.GetNumber() == num:
                        pad.SetSize(pcbnew.VECTOR2I(MM(w), MM(h)))

    def tidy_text(self):
        """Silkscreen keeps references for ICs, connectors, switches, jumpers, test points and LEDs.
        Passive references move to the fab layer, which goes in the assembly drawing."""
        keep = ('U', 'J', 'SW', 'JP', 'TP', 'D', 'Y', 'AE')
        for p in self.parts.values():
            p.fp.Value().SetVisible(False)
            ref = p.fp.Reference()
            ref.SetTextSize(pcbnew.VECTOR2I(MM(1.0), MM(1.0)))   # JLC silk minimum
            ref.SetTextThickness(MM(0.15))
            r = p.ref.rstrip('0123456789')
            if r not in keep:
                ref.SetLayer(pcbnew.B_Fab if p.fp.IsFlipped() else pcbnew.F_Fab)
            if r == 'H':
                ref.SetVisible(False)


    # ------------------------------------------------------------ net classes, zones, keep-outs
    LAYERS = {'F.Cu': pcbnew.F_Cu, 'In1.Cu': pcbnew.In1_Cu, 'In2.Cu': pcbnew.In2_Cu, 'B.Cu': pcbnew.B_Cu}

    def netclasses(self):
        ns = self.board.GetDesignSettings().m_NetSettings
        self.class_of = {}
        for cls, pins in plan.CLASS_PINS.items():
            for ref, pad in pins:
                n = self.net_of(ref, pad) if ref in self.comps else None
                if n and not n.startswith('unconnected') and n != 'GND':
                    self.class_of.setdefault(n, cls)
        for cls, names in plan.CLASS_NETS.items():
            for n in names:
                if n in self.nets:
                    self.class_of[n] = cls
        for n in self.iso_nets:
            self.class_of[n] = 'ISO'
        objs = {}
        for name, (w, cl, vd, vdr, dw, dg) in plan.NETCLASSES.items():
            nc = ns.m_DefaultNetClass if name == 'Default' else pcbnew.NETCLASS(name)
            nc.SetTrackWidth(MM(w)); nc.SetClearance(MM(cl)); nc.SetViaDiameter(MM(vd)); nc.SetViaDrill(MM(vdr))
            nc.SetDiffPairWidth(MM(dw)); nc.SetDiffPairGap(MM(dg))
            if name != 'Default':
                ns.m_NetClasses[name] = nc
            objs[name] = nc
        for n, cls in self.class_of.items():
            self.netinfo[n].SetNetClass(objs[cls])
        ds = self.board.GetDesignSettings()
        ds.m_TrackMinWidth = MM(0.15); ds.m_MinClearance = MM(0.15)
        ds.m_ViasMinSize = MM(0.45); ds.m_MinThroughDrill = MM(0.3)
        ds.m_CopperEdgeClearance = MM(0.3); ds.m_HoleToHoleMin = MM(0.5)

    def zone(self, layer, net, prio, poly, clearance=None):
        z = pcbnew.ZONE(self.board)
        z.SetLayer(self.LAYERS[layer])
        z.SetNetCode(self.netinfo[net].GetNetCode())
        o = z.Outline(); o.NewOutline()
        for x, y in poly:
            v = kxy(x, y); o.Append(v.x, v.y)
        z.SetAssignedPriority(prio)
        z.SetLocalClearance(MM(clearance or plan.ZONE_CLEARANCE))
        z.SetMinThickness(MM(plan.ZONE_MIN_WIDTH))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)
        z.SetThermalReliefGap(MM(0.25)); z.SetThermalReliefSpokeWidth(MM(0.4))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        z.SetZoneName(f'{net} {layer}')
        self.board.Add(z)
        return z

    def zones(self):
        for layer, net, prio, poly in plan.ZONES:
            if net in self.netinfo:
                self.zone(layer, net, prio, poly)
        rp = plan.RTN_PATCH
        if rp['part'] in self.parts:
            p = self.parts[rp['part']]
            net = self.net_of(rp['part'], rp['pad'])
            xs = [x for n, x, y in p.all_pads() if n == rp['pad']]; ys = [y for n, x, y in p.all_pads() if n == rp['pad']]
            cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
            w, h = rp['size']
            z = self.zone(rp['layer'], net, 5, [(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)], 0.5)
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        for k in plan.KEEPOUTS:
            z = pcbnew.ZONE(self.board)
            z.SetIsRuleArea(True)
            z.SetLayerSet(pcbnew.LSET.AllCuMask(4))
            z.SetDoNotAllowCopperPour(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True)
            z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
            o = z.Outline(); o.NewOutline()
            x0, y0, x1, y1 = k['rect']
            for x, y in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]:
                v = kxy(x, y); o.Append(v.x, v.y)
            z.SetZoneName(k['name'])
            self.board.Add(z)

    # ------------------------------------------------------------ scripted RF tracks
    def track(self, net, a, b, width, layer=pcbnew.F_Cu):
        t = pcbnew.PCB_TRACK(self.board)
        t.SetStart(kxy(*a)); t.SetEnd(kxy(*b)); t.SetWidth(MM(width)); t.SetLayer(layer)
        t.SetNetCode(self.netinfo[net].GetNetCode())
        t.SetLocked(True)
        self.board.Add(t)

    def thermal_vias(self):
        for ref, tv in plan.THERMAL_VIAS.items():
            if ref not in self.parts:
                continue
            p = self.parts[ref]
            net = self.net_of(ref, tv['pad'])
            pads = [(x, y) for n, x, y in p.all_pads() if n == tv['pad']]
            cx = sum(x for x, _ in pads) / len(pads); cy = sum(y for _, y in pads) / len(pads)
            nx, ny = tv['grid'] if p.rot % 180 == 90 else tv['grid'][::-1]
            px, py = tv['pitch'] if p.rot % 180 == 90 else tv['pitch'][::-1]
            for i in range(nx):
                for j in range(ny):
                    v = pcbnew.PCB_VIA(self.board)
                    v.SetPosition(kxy(cx + (i - (nx - 1) / 2) * px, cy + (j - (ny - 1) / 2) * py))
                    v.SetDrill(MM(tv['drill'])); v.SetWidth(MM(tv['size']))
                    v.SetNetCode(self.netinfo[net].GetNetCode()); v.SetLocked(True)
                    self.board.Add(v)

    def stitch(self):
        """GND vias at the ground pads of RF parts and a fence along the 50 ohm tracks."""
        obst = []   # (x, y, radius) of copper that a new via must clear
        for p in self.parts.values():
            if not p.placed or p.fp.IsFlipped() and False:
                continue
            for pad in p.fp.Pads():
                x, y = bxy(pad.GetPosition())
                sz = pad.GetBoundingBox()
                r = max(pcbnew.ToMM(sz.GetWidth()), pcbnew.ToMM(sz.GetHeight())) / 2
                obst.append((x, y, r, pad.GetNetname(), pcbnew.ToMM(sz.GetWidth()) / 2, pcbnew.ToMM(sz.GetHeight()) / 2))
        segs = []
        for t in self.board.GetTracks():
            if t.GetClass() == 'PCB_TRACK':
                segs.append((bxy(t.GetStart()), bxy(t.GetEnd()), pcbnew.ToMM(t.GetWidth()) / 2, t.GetNetname()))
        vias = []
        VR, CL = 0.3, 0.2      # via radius, clearance
        def seg_dist(px, py, a, b_):
            ax, ay = a; bx_, by = b_
            dx, dy = bx_ - ax, by - ay
            L = dx * dx + dy * dy
            t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
            return math.hypot(px - (ax + t * dx), py - (ay + t * dy))
        def free(x, y):
            if not (1.0 < x < plan.BOARD_W - 1.0 and 1.0 < y < plan.BOARD_H - 1.0):
                return False
            k = plan.ANT_KEEPOUT
            if k[0] - 0.5 < x < k[2] + 0.5 and k[1] - 0.5 < y < k[3] + 0.5:
                return False
            r = plan.ISO_CLEAR
            if r[0] < x < r[2] and r[1] < y < r[3]:
                return False
            for ox, oy, rr, net, hw, hh in obst:
                if abs(x - ox) < hw + VR + CL and abs(y - oy) < hh + VR + CL:
                    return False
            for a, b_, hw, net in segs:
                if seg_dist(x, y, a, b_) < hw + VR + CL:
                    return False
            for vx, vy in vias:
                if math.hypot(x - vx, y - vy) < 2 * VR + 0.25:
                    return False
            return True
        def add(x, y):
            v = pcbnew.PCB_VIA(self.board)
            v.SetPosition(kxy(x, y)); v.SetDrill(MM(0.3)); v.SetWidth(MM(0.6))
            v.SetNetCode(self.netinfo['GND'].GetNetCode()); v.SetLocked(True)
            self.board.Add(v); vias.append((x, y))
        n_pad = 0
        for p in self.parts.values():
            if not p.placed or not p.ref.startswith(plan.STITCH_PARTS_PREFIX):
                continue
            for pad in p.fp.Pads():
                if pad.GetNetname() != 'GND':
                    continue
                x, y = bxy(pad.GetPosition())
                hw = pcbnew.ToMM(pad.GetBoundingBox().GetWidth()) / 2
                hh = pcbnew.ToMM(pad.GetBoundingBox().GetHeight()) / 2
                for dx, dy in [(0, hh + 0.55), (0, -hh - 0.55), (hw + 0.55, 0), (-hw - 0.55, 0)]:
                    if free(x + dx, y + dy):
                        add(x + dx, y + dy); n_pad += 1
                        break
        n_fence = 0
        for a, b_, hw, net in segs:
            if self.class_of.get(net) != 'RF50' or hw < 0.15:
                continue
            L = math.hypot(b_[0] - a[0], b_[1] - a[1])
            if L < 0.5:
                continue
            ux, uy = (b_[0] - a[0]) / L, (b_[1] - a[1]) / L
            nx, ny = -uy, ux
            k = 0.0
            while k <= L:
                px, py = a[0] + ux * k, a[1] + uy * k
                for sgn in (1, -1):
                    x, y = px + sgn * nx * plan.FENCE_OFFSET, py + sgn * ny * plan.FENCE_OFFSET
                    if free(x, y):
                        add(x, y); n_fence += 1
                k += plan.FENCE_PITCH
        self.log.append(f'stitch: {n_pad} ground-pad vias, {n_fence} fence vias')

    def rules_file(self, out):
        """Custom design rules, next to the board."""
        edge = ' || '.join(f"A.memberOfFootprint('{r}')" for r in plan.EDGE_PARTS) or 'false'
        edge_b = edge.replace('A.', 'B.')
        # graphics with no net inside isolated-side footprints (solder-jumper shapes) are not a barrier breach
        iso_fp = ''.join(f" && !B.memberOfFootprint('{r}')" for r in sorted(self.iso_parts))
        # isolated-side nets by name, so the barrier rules do not depend on net class pattern matching
        iso_a = '(' + ' || '.join(f"A.NetName == '{n}'" for n in sorted(self.iso_nets)) + ')'
        iso_b = iso_a.replace('A.NetName', 'B.NetName')
        txt = f"""(version 1)
# Generated by tools/pcbgen. Edit here or in KiCad's custom rules editor.
# Board-wide minimums (track, clearance, via, edge, silk) are in
# Board Setup > Constraints, from plan.FAB_RULES.

# ---- JLCPCB 4-layer fab checks (standard price) ----

(rule "JLC: via drill and diameter"
  (condition "A.Type == 'Via'")
  (constraint hole_size (min 0.2mm))
  (constraint via_diameter (min 0.45mm))
  (constraint annular_width (min 0.125mm)))

(rule "JLC: plated hole ring and clearance"
  (condition "A.Type == 'Pad' && A.isPlated()")
  (constraint annular_width (min 0.15mm))
  (constraint hole_clearance (min 0.28mm)))

(rule "JLC: smallest unplated hole"
  (condition "A.Type == 'Pad' && !A.isPlated()")
  (constraint hole_size (min 0.5mm)))

(rule "JLC: plated hole range"
  (condition "A.Type == 'Pad' && A.isPlated()")
  (constraint hole_size (min 0.3mm) (max 6.3mm)))

# ---- design rules ----

(rule "24 V at fine-pitch IC pins"
  (condition "A.hasNetclass('HV24') && A.Type == 'Pad' && (A.memberOfFootprint('U103') || A.memberOfFootprint('U101'))")
  (constraint clearance (min 0.2mm)))

(rule "Edge-launch connectors reach the board edge"
  (condition "{edge} || {edge_b}")
  (constraint edge_clearance (min 0mm)))

(rule "Antenna ground arm joins the ground pour"
  (condition "A.memberOfFootprint('AE201') || B.memberOfFootprint('AE201')")
  (constraint clearance (min 0mm)))

(rule "Shared-pad RF selector (R203 / R204)"
  (condition "(A.Reference == 'R203' && B.Reference == 'R204') || (A.Reference == 'R204' && B.Reference == 'R203')")
  (constraint courtyard_clearance (min 0mm))
  (severity ignore))

(rule "Shared-pad RF selector silk (R203 / R204)"
  (condition "(A.memberOfFootprint('R203') && B.memberOfFootprint('R204')) || (A.memberOfFootprint('R204') && B.memberOfFootprint('R203'))")
  (constraint silk_clearance (min 0mm))
  (severity ignore))

(rule "50 ohm neck-down at IC pins"
  (condition "A.hasNetclass('RF50') && A.Type == 'Track'")
  (constraint track_width (min 0.2mm) (opt 0.35mm)))

(rule "Isolation barrier"
  (condition "{iso_a} && !{iso_b} && B.Type != 'Zone'{iso_fp}")
  (constraint clearance (min 3mm)))

(rule "Isolation barrier at U502 pins"
  (condition "{iso_a} && A.Type == 'Pad' && A.memberOfFootprint('U502') && B.Type == 'Pad' && B.memberOfFootprint('U502')")
  (constraint clearance (min 0.2mm)))
"""
        open(os.path.splitext(out)[0] + '.kicad_dru', 'w').write(txt)

    def rf_tracks(self):
        """Straight 50 ohm links between pads of one RF net that sit on one horizontal line."""
        w = plan.NETCLASSES['RF50'][0]
        n_seg = 0
        for net, cls in self.class_of.items():
            if cls != 'RF50':
                continue
            pads = []
            for ref, pad in self.nets[net]:
                p = self.parts.get(ref)
                if p is not None and p.placed:
                    pads += [(x, y) for n, x, y in p.all_pads() if n == pad]
            rows = {}
            for x, y in pads:
                rows.setdefault(round(y, 2), []).append(x)
            necks = {}
            for ref, pad, nw, nl in plan.RF_NECK:
                if ref in self.parts and self.net_of(ref, pad) == net:
                    for n, x, y in self.parts[ref].all_pads():
                        if n == pad:
                            necks[(round(x, 3), round(y, 2))] = (nw, nl)
            for y, xs in rows.items():
                xs = sorted(set(round(x, 3) for x in xs))
                for a, b_ in zip(xs, xs[1:]):
                    if b_ - a >= 12:
                        continue
                    na, nb = necks.get((a, y)), necks.get((b_, y))
                    if na:
                        self.track(net, (a, y), (a + na[1], y), na[0]); a = a + na[1]
                    if nb:
                        self.track(net, (b_ - nb[1], y), (b_, y), nb[0]); b_ = b_ - nb[1]
                    self.track(net, (a, y), (b_, y), w); n_seg += 1
        for net, a, b_ in self.stubs:
            self.track(net, a, b_, w); n_seg += 1
        for width, pts in plan.RF_LINES:
            xy, net = [], None
            for q in pts:
                if q[0] == 'pad':
                    if q[1] not in self.parts:
                        xy = None; break
                    xy.append(self.parts[q[1]].pad_xy(q[2])); net = net or self.net_of(q[1], q[2])
                else:
                    xy.append(q)
            if not xy or not net:
                continue
            for a, b_ in zip(xy, xy[1:]):
                self.track(net, a, b_, width); n_seg += 1
        # antenna feed: from the last chain pad on the feed net up to the antenna pad
        if 'AE201' in self.parts:
            net = self.net_of('AE201', '1')
            fx, fy = self.parts['AE201'].pad_xy('1')
            others = [(x, y) for ref, pad in self.nets[net] if ref != 'AE201' for n, x, y in self.parts[ref].all_pads() if n == pad]
            if others:
                x0, y0 = min(others, key=lambda q: q[0])
                m = 0.8
                self.track(net, (x0, y0), (fx + m, y0), w); self.track(net, (fx + m, y0), (fx, y0 + m), w)
                self.track(net, (fx, y0 + m), (fx, fy), w)
        self.log.append(f'rf: {n_seg} straight 50 ohm segments')

    def project_file(self, out):
        """Net class membership lives in the project file, next to the board."""
        import json
        pro = os.path.splitext(out)[0] + '.kicad_pro'
        d = json.load(open(pro)) if os.path.exists(pro) else {'meta': {'filename': os.path.basename(pro), 'version': 1}}
        ns = d.setdefault('net_settings', {})
        # KiCad matches a pattern as a regular expression when it is one, so 'Net-(D502-A1)' would miss
        # the net of that name: escape the regex characters so every pattern matches its one net exactly
        ns['netclass_patterns'] = [{'netclass': cls, 'pattern': re.sub(r'([\\^$.|?*+()\[\]{}])', r'\\\1', n)}
                                   for n, cls in sorted(self.class_of.items())]
        d['meta']['filename'] = os.path.basename(pro)
        apply_fab_rules(d)
        json.dump(d, open(pro, 'w'), indent=2)

    def run(self, out):
        self.setup(); self.outline(); self.load_parts(); self.find_iso()
        self.fixed(); self.chains(); self.reserve_rf(); self.auto(); self.park(); self.fix_pads(); self.tidy_text()
        self.netclasses(); self.zones(); self.rf_tracks(); self.thermal_vias(); self.stitch(); self.rules_file(out)
        for lyr in (pcbnew.In1_Cu, pcbnew.In2_Cu):
            self.board.SetLayerType(lyr, pcbnew.LT_POWER)
        self.board.Save(out)
        self.project_file(out)
        b2 = pcbnew.LoadBoard(out)
        fanout(b2, self.log)
        b2.Save(out)
        import subprocess
        r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'escape.py'), out, out],
                           capture_output=True, text=True)
        self.log += [l for l in r.stdout.splitlines() if l.startswith('escape')]
        # pins escape.py had no room for: search wider (bent stubs, any direction, real copper shapes)
        stuck = [w for l in r.stdout.splitlines() if 'no room at' in l for w in l.split('no room at')[1].split()]
        if stuck:
            r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'patch_planes.py'),
                                out, out] + stuck, capture_output=True, text=True)
            self.log += [l for l in r.stdout.splitlines() if l.startswith('patch')]
        placed = sum(1 for p in self.parts.values() if p.placed)
        print(f'{len(self.parts)} parts, {len(self.nets)} nets, isolated side: {len(self.iso_parts)} parts')
        print('\n'.join(self.log) or 'no placement warnings')


if __name__ == '__main__':
    if len(sys.argv) > 3:
        FPDIR = sys.argv[3]
    Builder(sys.argv[1]).run(sys.argv[2])
