#!/usr/bin/env python3
"""Build the impedance test coupon as its own board (hardware/coupon/coupon.kicad_pcb).

Same JLC04161H-7628 stackup as the main board, ordered alongside it.
Three pieces joined by mouse-bite tabs, so every line runs edge to edge
for the SMA edge-launch connectors:

  top piece    100 x 12 mm   0.35 mm microstrip, 100 mm  (J707/J708)
  bottom left   50 x 36 mm   0.30 / 0.35 / 0.40 mm microstrip, 50 mm
  bottom right  50 x 36 mm   CPWG and 0.35 mm with no solder mask, 50 mm

Fit connectors only on the lines being measured, after breaking the
pieces apart.

Usage: python3 coupon.py <out.kicad_pcb>
"""
import math, sys, os
import pcbnew
from shapely.geometry import box
from shapely.ops import unary_union

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

MM = pcbnew.FromMM
FPDIR = '/usr/share/kicad/footprints'
X0, Y0 = 50.0, 100.0          # page position of the coupon's lower-left corner

def kxy(x, y):
    return pcbnew.VECTOR2I(MM(X0 + x), MM(Y0 - y))

# ----------------------------------------------------------------- plan
GAP = 2.0                                   # router slot between pieces
BOT_H = 36.0     # 11.5 mm line pitch so neighbouring SMA bodies (11.2 mm courtyard) all fit at once
PIECES = {
    'BL': (0.0, 0.0, 50.0, BOT_H),
    'BR': (50.0 + GAP, 0.0, 100.0 + GAP, BOT_H),
    'T':  (1.0, BOT_H + GAP, 101.0, BOT_H + GAP + 12.0),
}
TAB_W = 3.0
TABS_X = [12.0, 38.0, 64.0, 90.0]           # tabs across the horizontal slot
BITE_D, BITE_PITCH, BITE_N = 0.5, 0.75, 4   # mouse-bite NPTH holes per edge

MS_GAP = 0.5        # top-layer ground clearance for microstrip (stackup.md)
# CPWG geometry: same as the main board RF lines, so the coupon measures what was built.
# Conformal-map estimate on JLC04161H-7628 (h 0.2104, er 4.4): about 50 ohm with copper and mask.
CPWG_W, CPWG_GAP = 0.35, 0.25   # matches the main board RF50 lines (0.35 track, 0.25 pour clearance)

# ref pair, piece, y, width, kind, label
LINES = [
    (('J701', 'J702'), 'BL', 29.5, 0.30, 'ms', '0.30 MS 50mm'),
    (('J703', 'J704'), 'BL', 18.0, 0.35, 'ms', '0.35 MS 50mm'),
    (('J705', 'J706'), 'BL', 6.5, 0.40, 'ms', '0.40 MS 50mm'),
    (('J709', 'J710'), 'BR', 24.0, CPWG_W, 'cpwg', f'CPWG {CPWG_W:.2f}/{CPWG_GAP:.2f} 50mm'),
    (('J711', 'J712'), 'BR', 12.0, 0.35, 'nomask', '0.35 MS no mask 50mm'),
    (('J707', 'J708'), 'T', BOT_H + GAP + 6.0, 0.35, 'ms', '0.35 MS 100mm'),
]
FENCE_PITCH = 1.6
FENCE_START = 3.5    # keep vias this far from the connector centre
VIA_D, VIA_DRILL = 0.6, 0.3
EDGE_INSET = 0.5     # pours pulled back from the board edge


class Coupon:
    def __init__(self):
        # The coupon connectors are excluded from the main board in the
        # schematic, so a netlist no longer carries them: they are defined here.
        self.comps = {}
        self.b = pcbnew.BOARD()
        self.nets = {}

    def net(self, name):
        if name not in self.nets:
            ni = pcbnew.NETINFO_ITEM(self.b, name)
            self.b.Add(ni)
            self.nets[name] = ni
        return self.nets[name]

    def setup(self):
        b = self.b
        b.SetCopperLayerCount(4)
        b.SetLayerName(pcbnew.In1_Cu, 'L2.GND')
        b.SetLayerName(pcbnew.In2_Cu, 'L3.PWR')
        ds = b.GetDesignSettings()
        ds.SetAuxOrigin(kxy(0, 0)); ds.SetGridOrigin(kxy(0, 0))
        tb = b.GetTitleBlock()
        tb.SetTitle('comm-bridge impedance test coupon')
        tb.SetRevision('A')
        tb.SetCompany('Ryan Lush')
        tb.SetComment(0, 'JLC04161H-7628, 1.6 mm, same panel order as the main board')

    # ------------------------------------------------------------- outline
    def outline(self):
        shapes = [box(*p) for p in PIECES.values()]
        for x in TABS_X:
            shapes.append(box(x - TAB_W / 2, BOT_H - 0.01, x + TAB_W / 2, BOT_H + GAP + 0.01))
        self.panel = unary_union(shapes)
        assert self.panel.geom_type == 'Polygon', 'pieces are not joined'
        ring = list(self.panel.exterior.coords)
        for a, c in zip(ring, ring[1:]):
            s = pcbnew.PCB_SHAPE(self.b)
            s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts)
            s.SetStart(kxy(*a)); s.SetEnd(kxy(*c)); s.SetWidth(MM(0.1))
            self.b.Add(s)
        # Mouse bites: a row of NPTH holes on each piece edge across every tab.
        for x in TABS_X:
            for yy in (BOT_H, BOT_H + GAP):
                for i in range(BITE_N):
                    hx = x - (BITE_N - 1) * BITE_PITCH / 2 + i * BITE_PITCH
                    self.npth(hx, yy, BITE_D)

    def npth(self, x, y, d):
        fp = pcbnew.FOOTPRINT(self.b)
        fp.SetReference(''); fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
        pad = pcbnew.PAD(fp)
        pad.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
        pad.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
        pad.SetSize(pcbnew.VECTOR2I(MM(d), MM(d))); pad.SetDrillSize(pcbnew.VECTOR2I(MM(d), MM(d)))
        ls = pcbnew.LSET.AllCuMask(4); ls.AddLayer(pcbnew.F_Mask); ls.AddLayer(pcbnew.B_Mask)
        pad.SetLayerSet(ls)
        fp.Add(pad)
        fp.SetPosition(kxy(x, y))
        fp.SetAttributes(pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_BOARD_ONLY)
        self.b.Add(fp)

    # ------------------------------------------------------------- parts and lines
    def connector(self, ref, x, y, rot, netname, gnd):
        fp = pcbnew.FootprintLoad(f'{FPDIR}/Connector_Coaxial.pretty', 'SMA_Amphenol_132289_EdgeMount')
        fp.SetReference(ref); fp.SetValue('Amphenol 132289')
        fp.SetPosition(kxy(x, y)); fp.SetOrientationDegrees(rot)
        fp.Value().SetVisible(False)
        # Hand-fitted after the pieces are broken apart.
        fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
        for p in fp.Pads():
            p.SetNet(self.net(gnd if p.GetNumber() == '2' else netname))
        self.b.Add(fp)
        return fp

    def track(self, net, a, c, w, layer=pcbnew.F_Cu):
        t = pcbnew.PCB_TRACK(self.b)
        t.SetStart(kxy(*a)); t.SetEnd(kxy(*c)); t.SetWidth(MM(w)); t.SetLayer(layer)
        t.SetNet(net); t.SetLocked(True)
        self.b.Add(t)

    def via(self, x, y, gnd):
        v = pcbnew.PCB_VIA(self.b)
        v.SetPosition(kxy(x, y)); v.SetWidth(MM(VIA_D)); v.SetDrill(MM(VIA_DRILL))
        v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(self.net(gnd))
        self.b.Add(v)

    def text(self, s, x, y, h=1.0, layer=pcbnew.F_SilkS):
        t = pcbnew.PCB_TEXT(self.b)
        t.SetText(s); t.SetPosition(kxy(x, y)); t.SetLayer(layer)
        t.SetTextSize(pcbnew.VECTOR2I(MM(h), MM(h))); t.SetTextThickness(MM(h * 0.15))
        self.b.Add(t)

    def rect_zone(self, layer, net, x0, y0, x1, y1, prio, clearance, rule=False):
        z = pcbnew.ZONE(self.b)
        z.SetLayer(layer)
        if net:
            z.SetNet(net)
        o = z.Outline(); o.NewOutline()
        for x, y in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]:
            v = kxy(x, y); o.Append(v.x, v.y)
        z.SetAssignedPriority(prio)
        z.SetLocalClearance(MM(clearance))
        z.SetMinThickness(MM(0.2))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        self.b.Add(z)
        return z

    def lines(self):
        self.mask_openings = []
        for (ra, rb), piece, y, w, kind, label in LINES:
            x0, y0, x1, y1 = PIECES[piece]
            netname = 'LINE_' + ra[1:] + '_' + rb[1:]
            net = self.net(netname)
            # Footprint origin is pad 1; the board edge sits 2.54 mm toward the body.
            xa, xb = x0 + 2.54, x1 - 2.54
            gnd = 'GND_' + piece   # each piece is its own board once broken off
            self.connector(ra, xa, y, 180, netname, gnd)
            self.connector(rb, xb, y, 0, netname, gnd)
            self.track(net, (xa, y), (xb, y), w)
            gap = CPWG_GAP if kind == 'cpwg' else MS_GAP
            off = w / 2 + gap + VIA_D / 2 + (0.15 if kind == 'cpwg' else 0.3)
            n = int((xb - xa - 2 * FENCE_START) / FENCE_PITCH)
            start = (xa + xb) / 2 - n * FENCE_PITCH / 2
            for i in range(n + 1):
                for s in (-1, 1):
                    self.via(start + i * FENCE_PITCH, y + s * off, gnd)
            # Ground vias at each connector's ground pads.
            for xc, d in ((xa, 1), (xb, -1)):
                for s in (-1, 1):
                    for dx in (0.0, 1.6 * d):
                        self.via(xc + dx, y + s * 4.25, gnd)
            if kind == 'cpwg':
                self.cpwg_band = (y, w)
            if kind == 'nomask':
                self.mask_openings.append((xa + 2.6, y - w / 2 - gap, xb - 2.6, y + w / 2 + gap))
            self.text(label, (x0 + x1) / 2, y + 2.6, 1.0)
        self.text('comm-bridge coupon rev A  JLC04161H-7628', 51.0, BOT_H + GAP + 2.2, 1.0)

    def zones(self):
        layers = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]
        for name, (x0, y0, x1, y1) in PIECES.items():
            gnd = self.net('GND_' + name)
            for L in layers:
                self.rect_zone(L, gnd, x0 + EDGE_INSET, y0 + EDGE_INSET, x1 - EDGE_INSET, y1 - EDGE_INSET, 1,
                               MS_GAP if L == pcbnew.F_Cu else 0.25)
        # CPWG: a higher-priority top pour around that line with the coplanar gap.
        y, w = self.cpwg_band
        x0, _, x1, _ = PIECES['BR']
        self.rect_zone(pcbnew.F_Cu, self.net('GND_BR'), x0 + EDGE_INSET, y - 3.0, x1 - EDGE_INSET, y + 3.0, 2, CPWG_GAP)
        for (a, c, d, e) in self.mask_openings:
            s = pcbnew.PCB_SHAPE(self.b)
            s.SetShape(pcbnew.SHAPE_T_RECT); s.SetLayer(pcbnew.F_Mask)
            s.SetStart(kxy(a, c)); s.SetEnd(kxy(d, e)); s.SetFilled(True); s.SetWidth(0)
            self.b.Add(s)

    def notes(self):
        notes = ['Impedance-controlled stackup JLC04161H-7628.',
                 'Break pieces apart before fitting SMA connectors.',
                 'Lines in mm: width, kind, length. MS = microstrip on L1 over L2.']
        for i, s in enumerate(notes):
            self.text(s, 0.0, -4.0 - 1.6 * i, 1.0, pcbnew.Cmts_User)

    def build(self, out):
        self.setup(); self.outline(); self.lines(); self.zones(); self.notes()
        self.b.Save(out)
        pro = os.path.splitext(out)[0] + '.kicad_pro'
        if not os.path.exists(pro):
            open(pro, 'w').write('{}\n')


if __name__ == '__main__':
    out = sys.argv[-1]
    Coupon().build(out)
    # Fill in a fresh process (filling a board just edited from Python crashes KiCad 7).
    import subprocess
    subprocess.run([sys.executable, '-c', 'import pcbnew,sys; b=pcbnew.LoadBoard(sys.argv[1]); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(sys.argv[1])', out], check=True)
    print('coupon written to', out)
