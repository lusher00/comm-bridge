#!/usr/bin/env python3
"""Route single connections on a finished board with a fine-grid two-layer A*.

Usage: python3 astar.py <in.kicad_pcb> <out.kicad_pcb> REF.PAD:REF.PAD[:width] ...

Each connection runs from the first pad to the second (same net). Obstacles are the board's
real copper shapes (KiCad Collide) with plan clearances, so what this draws passes DRC
without a margin guess. Vias are 0.45/0.2. Copper of the same net is free to cross, so a
connection may end on any track of the target pad's net that touches the target pad.
Run zone fill and DRC in a fresh process afterwards.
"""
import heapq, math, os, sys
import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plan

MM = pcbnew.FromMM
G = 0.05
CL = 0.16
VIA, DRILL, VIA_COST = 0.45, 0.2, 30
MARGIN = 5.0
LAYERS = (pcbnew.F_Cu, pcbnew.B_Cu)


def bxy(p):
    return (pcbnew.ToMM(p.x) - 50, 150 - pcbnew.ToMM(p.y))


def kxy(x, y):
    return pcbnew.VECTOR2I(MM(x + 50), MM(150 - y))


class Router:
    def __init__(self, board):
        self.b = board
        self.items = list(board.GetTracks()) + [p for f in board.GetFootprints() for p in f.Pads()]
        zones = list(board.Zones()) + [z for f in board.GetFootprints() for z in f.Zones()]   # footprint keep-outs too
        self.no_via = [z for z in zones if z.GetIsRuleArea() and z.GetDoNotAllowVias()]
        self.no_track = [z for z in zones if z.GetIsRuleArea() and z.GetDoNotAllowTracks()]
        self.edge = board.GetBoardEdgesBoundingBox()

    def near(self, x0, y0, x1, y1, lyr):
        out = []
        for it in self.items:
            if not it.IsOnLayer(lyr):
                continue
            bb = it.GetBoundingBox()
            ax, ay = bxy(bb.GetOrigin()); bx_, by = bxy(bb.GetEnd())
            if max(ax, bx_) < x0 - 1 or min(ax, bx_) > x1 + 1 or max(ay, by) < y0 - 1 or min(ay, by) > y1 + 1:
                continue
            out.append(it)
        return out

    def route(self, pa, pb, width, plane=None, shift=(0.0, 0.0)):
        net = pa.GetNetCode()
        (ax, ay) = bxy(pa.GetPosition())
        if plane is not None:
            # goal: any spot near the pad where a via lands in the plane
            bx_, by = ax, ay
        else:
            bx_, by = bxy(pb.GetPosition())
        m = MARGIN * (1.8 if plane is not None else 1)
        x0, y0 = min(ax, bx_) - m, min(ay, by) - m
        x1, y1 = max(ax, bx_) + m, max(ay, by) + m
        x0, y0 = max(x0, 0.5) + shift[0], max(y0, 0.5) + shift[1]
        x1, y1 = min(x1, plan.BOARD_W - 0.5), min(y1, plan.BOARD_H - 0.5)
        nx, ny = int((x1 - x0) / G) + 1, int((y1 - y0) / G) + 1
        def ncl(it):
            try:
                return plan.NETCLASSES.get(it.GetNetClassName(), plan.NETCLASSES['Default'])[1]
            except Exception:
                return 0.15
        own = ncl(pa) if pa.GetNetCode() else 0.15
        # (item, clearance in nm): the larger of the two net classes' clearances, at least CL
        near = {l: [(it, MM(max(CL, own, ncl(it)))) for it in self.near(x0, y0, x1, y1, l) if it.GetNetCode() != net]
                for l in LAYERS}
        # drilled holes (NPTH mounting holes have no copper, so the copper test misses them)
        holes = []
        for f in self.b.GetFootprints():
            for p_ in f.Pads():
                if p_.GetDrillSize().x > 0:
                    hx, hy = bxy(p_.GetPosition())
                    if x0 - 3 < hx < x1 + 3 and y0 - 3 < hy < y1 + 3:
                        holes.append((p_.GetEffectiveHoleShape(), p_.GetNetCode() == net and net != 0))
        same_vias = [bxy(t.GetPosition()) for t in self.b.GetTracks() if t.GetClass() == 'PCB_VIA' and t.GetNetCode() == net]
        HOLE_CL = MM(0.2)
        self._near, self._holes, self._width = near, holes, width
        probe = pcbnew.PCB_TRACK(self.b); probe.SetWidth(MM(width))
        vprobe = pcbnew.PCB_VIA(self.b); vprobe.SetWidth(MM(VIA)); vprobe.SetDrill(MM(DRILL))
        vprobe.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        free_cache, via_cache = {}, {}
        edge_cl = 0.3 + width / 2

        def xy(i, j):
            return x0 + i * G, y0 + j * G

        def free(i, j, l):
            k = (i, j, l)
            if k in free_cache:
                return free_cache[k]
            x, y = xy(i, j)
            ok = edge_cl < x < plan.BOARD_W - edge_cl and edge_cl < y < plan.BOARD_H - edge_cl
            if ok:
                p = kxy(x, y)
                probe.SetStart(p); probe.SetEnd(p); probe.SetLayer(l)
                s = probe.GetEffectiveShape(l)
                for it, c in near[l]:
                    if it.GetEffectiveShape(l).Collide(s, c):
                        ok = False
                        break
                if ok and any(z.IsOnLayer(l) and z.Outline().Collide(p, MM(width / 2 + 0.05)) for z in self.no_track):
                    ok = False
                if ok and any((not same) and hs.Collide(s, HOLE_CL) for hs, same in holes):
                    ok = False
            free_cache[k] = ok
            return ok

        def via_ok(i, j):
            k = (i, j)
            if k in via_cache:
                return via_cache[k]
            x, y = xy(i, j)
            p = kxy(x, y)
            ok = 0.6 < x < plan.BOARD_W - 0.6 and 0.6 < y < plan.BOARD_H - 0.6 and \
                not any(z.Outline().Collide(p, MM(VIA / 2 + 0.05)) for z in self.no_via)
            if ok and any(math.dist((x, y), v) < 0.47 for v in same_vias):
                ok = False
            if ok:
                vprobe.SetPosition(p)
                vs = vprobe.GetEffectiveHoleShape()
                if any(hs.Collide(vs, MM(0.26)) for hs, same in holes):
                    ok = False
            if ok:
                for l in LAYERS:
                    s = vprobe.GetEffectiveShape(l)
                    if any(it.GetEffectiveShape(l).Collide(s, c + MM(0.02)) for it, c in near[l]):
                        ok = False
                        break
            via_cache[k] = ok
            return ok

        def cell(x, y):
            return int(round((x - x0) / G)), int(round((y - y0) / G))

        la = pcbnew.F_Cu if pa.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu
        lb = la if plane is not None else (pcbnew.F_Cu if pb.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu)
        start = cell(ax, ay) + (la,)
        goal = cell(bx_, by)
        goal_l = [lb] if plane is not None or lb == la or not pb.IsOnLayer(la) else [pcbnew.F_Cu, pcbnew.B_Cu]
        h = (lambda i, j: 0.0) if plane is not None else (lambda i, j: math.hypot(i - goal[0], j - goal[1]))

        main_fill = []
        if plane is not None:
            # a via must land in a main piece of the plane, not in an island chopped off by a via field
            for z in plane:
                fp = z.GetFilledPolysList(z.GetLayer())
                outs = [fp.Outline(k) for k in range(fp.OutlineCount())]
                if outs:
                    big = max(o.Area() for o in outs)
                    main_fill += [fp.Outline(k) for k in range(fp.OutlineCount()) if fp.Outline(k).Area() > 0.2 * big]

        def at_goal(i, j, l):
            if plane is None:
                return (i, j) == goal and l in goal_l
            if math.hypot(i - start[0], j - start[1]) * G < 0.55:
                return False
            if not via_ok(i, j):
                return False
            p = kxy(*xy(i, j))
            return any(o.PointInside(p) for o in main_fill)
        openq = [(h(*start[:2]), 0.0, start, None)]
        came = {}
        best = {start: 0.0}
        moves = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)]
        # the pads themselves are same-net copper, so start/goal cells are always free
        n = 0
        while openq:
            f, g, node, parent = heapq.heappop(openq)
            if node in came:
                continue
            came[node] = parent
            i, j, l = node
            if at_goal(i, j, l):
                path = [node]
                while came[path[-1]] is not None:
                    path.append(came[path[-1]])
                return path[::-1], xy
            n += 1
            if n > 2500000:
                break
            for di, dj, c in moves:
                ni, nj = i + di, j + dj
                if not (0 <= ni < nx and 0 <= nj < ny):
                    continue
                nn = (ni, nj, l)
                if nn in came:
                    continue
                if not (((ni, nj) == goal and plane is None) or (ni, nj) == start[:2] or free(ni, nj, l)):
                    continue
                ng = g + c
                if ng < best.get(nn, 1e18):
                    best[nn] = ng
                    heapq.heappush(openq, (ng + h(ni, nj), ng, nn, node))
            ol = pcbnew.B_Cu if l == pcbnew.F_Cu else pcbnew.F_Cu
            nn = (i, j, ol)
            if nn not in came and via_ok(i, j) and (free(i, j, ol) or (i, j) == goal):
                ng = g + VIA_COST
                if ng < best.get(nn, 1e18):
                    best[nn] = ng
                    heapq.heappush(openq, (ng + h(i, j), ng, nn, node))
        return None, xy

    def seg_clear(self, a, c, l):
        t = pcbnew.PCB_TRACK(self.b); t.SetStart(kxy(*a)); t.SetEnd(kxy(*c)); t.SetWidth(MM(self._width)); t.SetLayer(l)
        s_ = t.GetEffectiveShape(l)
        if any(it.GetEffectiveShape(l).Collide(s_, cl) for it, cl in self._near[l]):
            return False
        return not any((not same) and hs.Collide(s_, MM(0.2)) for hs, same in self._holes)

    def smooth(self, path, xy):
        # pull the grid staircase straight: jump to the farthest cell on the same layer that a clear
        # horizontal, vertical or 45 degree segment reaches
        out = [path[0]]
        k = 0
        while k < len(path) - 1:
            i0, j0, l0 = path[k]
            nxt = k + 1
            for m in range(min(len(path) - 1, k + 160), k + 1, -1):
                i1, j1, l1 = path[m]
                if l1 != l0 or any(p[2] != l0 for p in path[k:m + 1]):
                    continue
                di, dj = i1 - i0, j1 - j0
                if not (di == 0 or dj == 0 or abs(di) == abs(dj)):
                    continue
                if self.seg_clear(xy(i0, j0), xy(i1, j1), l0):
                    nxt = m
                    break
            out.append(path[nxt])
            k = nxt
        return out

    def commit(self, path, xy, net, width, pa, pb):
        # compress straight runs; add vias at layer changes
        path = self.smooth(path, xy)
        added = []
        pts = [path[0]]
        for k in range(1, len(path) - 1):
            p0, p1, p2 = pts[-1], path[k], path[k + 1]
            if p1[2] != p0[2] or p2[2] != p1[2]:
                pts.append(p1)
                continue
            d1 = (p1[0] - p0[0], p1[1] - p0[1]); d2 = (p2[0] - p1[0], p2[1] - p1[1])
            if d1[0] * d2[1] - d1[1] * d2[0] != 0:
                pts.append(p1)
        pts.append(path[-1])
        # exact pad centres at the ends
        ends = {0: bxy(pa.GetPosition())}
        if pb is not None:
            ends[len(pts) - 1] = bxy(pb.GetPosition())
        coords = [ends.get(k, xy(p[0], p[1])) for k, p in enumerate(pts)]
        for k in range(len(pts) - 1):
            (i0, j0, l0), (i1, j1, l1) = pts[k], pts[k + 1]
            if l0 != l1:
                v = pcbnew.PCB_VIA(self.b); v.SetPosition(kxy(*coords[k])); v.SetWidth(MM(VIA)); v.SetDrill(MM(DRILL))
                v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNetCode(net); added.append(v)
                continue
            if coords[k] == coords[k + 1]:
                continue
            t = pcbnew.PCB_TRACK(self.b); t.SetStart(kxy(*coords[k])); t.SetEnd(kxy(*coords[k + 1]))
            t.SetWidth(MM(width)); t.SetLayer(l0); t.SetNetCode(net); added.append(t)
        # an @point goal or start on one copper layer only: drop a via where the path meets it
        # on the other layer
        for k, pad in ((len(pts) - 1, pb), (0, pa)):
            if pad is None or pad.GetClass() != 'PCB_VIA':
                continue
            want = getattr(pad, 'want_layer', None)
            if want is not None and pts[k][2] != want:
                v = pcbnew.PCB_VIA(self.b); v.SetPosition(kxy(*coords[k])); v.SetWidth(MM(VIA)); v.SetDrill(MM(DRILL))
                v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNetCode(net); added.append(v)
        for it in added:
            it.SetLocked(True); self.b.Add(it); self.items.append(it)
        return sum(1 for a in added if a.GetClass() == 'PCB_VIA')


def copper_layer(b, net, x, y, strict=False):
    """Layer of the same-net copper at a point: F.Cu unless only B.Cu copper is there.
    A via or pad there reaches both, so F.Cu is fine. strict: None when both layers are
    there (a via, or tracks on both), the one layer otherwise."""
    p = kxy(x, y)
    on = set()
    for t in b.GetTracks():
        if t.GetNetCode() != net:
            continue
        if t.GetClass() == 'PCB_VIA':
            if t.HitTest(p):
                return None if strict else pcbnew.F_Cu
        elif pcbnew.SEG(t.GetStart(), t.GetEnd()).Distance(p) <= t.GetWidth() // 2:
            on.add(t.GetLayer())
    if strict:
        return next(iter(on)) if len(on) == 1 else None
    return pcbnew.B_Cu if on == {pcbnew.B_Cu} else pcbnew.F_Cu


def main(src, dst, conns):
    b = pcbnew.LoadBoard(src)
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    r = Router(b)
    for c in conns:
        parts = c.split(':')
        width = float(parts[2]) if len(parts) > 2 and parts[2] else 0.15
        global CL
        CL = float(parts[3]) if len(parts) > 3 else 0.16
        if parts[0].startswith('@'):
            # start on a point of existing copper (a dangling track end); net from that copper
            sx, sy = map(float, parts[0][1:].split(','))
            best = None
            for t in b.GetTracks():
                if t.GetClass() == 'PCB_VIA':
                    d = math.dist((sx, sy), bxy(t.GetPosition()))
                else:
                    d = pcbnew.ToMM(pcbnew.SEG(t.GetStart(), t.GetEnd()).Distance(kxy(sx, sy)))
                if best is None or d < best[0]:
                    best = (d, t)
            pa = pcbnew.PCB_VIA(b); pa.SetPosition(kxy(sx, sy))
            pa.want_layer = copper_layer(b, best[1].GetNetCode(), sx, sy, strict=True)
            pa.SetLayerPair(*[pa.want_layer or pcbnew.F_Cu] * 2)
            pa.SetNetCode(best[1].GetNetCode())
        else:
            ra, na = parts[0].split('.')
            pa = fps[ra].FindPadByNumber(na)
        if parts[1] == '@plane':
            lname = plan.FANOUT[pa.GetNetname()][0]
            planes = [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetNetCode() == pa.GetNetCode()
                      and z.GetLayer() == {'In1.Cu': pcbnew.In1_Cu, 'In2.Cu': pcbnew.In2_Cu}[lname]]
            for sh in [(0, 0), (G / 2, 0), (0, G / 2), (G / 2, G / 2), (G / 4, G / 4), (3 * G / 4, 3 * G / 4)]:
                path, xy = r.route(pa, None, width, plane=planes, shift=sh)
                if path:
                    break
            if not path:
                print(f'astar: no path for {c}')
                continue
            r.commit(path, xy, pa.GetNetCode(), width, pa, None)
            i, j, l = path[-1]
            v = pcbnew.PCB_VIA(b); v.SetPosition(kxy(*xy(i, j))); v.SetWidth(MM(VIA)); v.SetDrill(MM(DRILL))
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNetCode(pa.GetNetCode()); v.SetLocked(True); b.Add(v); r.items.append(v)
            print(f'astar: routed {c} to a new via at {tuple(round(q, 2) for q in xy(i, j))} ({len(path)} cells)')
            continue
        if parts[1].startswith('@') and ',' in parts[1]:
            # a point on same-net copper (F.Cu), e.g. a dangling track end
            gx, gy = map(float, parts[1][1:].split(','))
            dummy = pcbnew.PCB_VIA(b); dummy.SetPosition(kxy(gx, gy))
            dummy.want_layer = copper_layer(b, pa.GetNetCode(), gx, gy, strict=True)
            dummy.SetLayerPair(*[dummy.want_layer or pcbnew.F_Cu] * 2)
            path, xy = r.route(pa, dummy, width)
            if not path:
                print(f'astar: no path for {c}')
                continue
            nv = r.commit(path, xy, pa.GetNetCode(), width, pa, dummy)
            print(f'astar: routed {c} ({len(path)} cells, {nv} vias)')
            continue
        if parts[1] == '@via':
            # nearest through via of the same net
            pa_xy = bxy(pa.GetPosition())
            cands = sorted((t for t in b.GetTracks() if t.GetClass() == 'PCB_VIA' and t.GetNetCode() == pa.GetNetCode()
                            and math.dist(bxy(t.GetPosition()), pa_xy) > 0.5),
                           key=lambda t: math.dist(bxy(t.GetPosition()), pa_xy))[:10]
            for pb in cands:
                path, xy = r.route(pa, pb, width)
                if path:
                    break
            if not path:
                print(f'astar: no path for {c}')
                continue
            nv = r.commit(path, xy, pa.GetNetCode(), width, pa, pb)
            print(f'astar: routed {c} to via at {bxy(pb.GetPosition())} ({len(path)} cells, {nv} vias)')
            continue
        else:
            rb, nb = parts[1].split('.')
            pb = fps[rb].FindPadByNumber(nb)
        path, xy = r.route(pa, pb, width)
        if not path:
            print(f'astar: no path for {c}')
            continue
        nv = r.commit(path, xy, pa.GetNetCode(), width, pa, pb)
        print(f'astar: routed {c} ({len(path)} cells, {nv} vias)')
    b.Save(dst)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
