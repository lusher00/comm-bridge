"""comm-bridge rev A board plan: outline, fixed placements and placement rules.

Coordinates are millimetres on the board, x to the right and y up,
with (0, 0) at the bottom-left corner of the main board, top view.
Rotation is degrees counter-clockwise, as KiCad shows it.
"""
BOARD_W, BOARD_H, CORNER_R = 100.0, 100.0, 3.0
PAGE_X, PAGE_Y = 50.0, 50.0          # page position of the board's top-left corner

# Antenna keep-out: no copper and no parts on any layer.
ANT_KEEPOUT = (0.0, 93.8, 22.0, 100.0)            # x0, y0, x1, y1

# Isolated RS-485 side. ISO_COPPER is where VISO / ISO_GND copper may be.
# ISO_CLEAR is the area logic-side copper and parts must stay out of.
ISO_COPPER = (76.4, 16.0, 100.0, 39.5)
ISO_BARRIER_X = 73.4       # x where the isolation gap starts (U502 logic pins are left of it)
ISO_CLEAR = (70.0, 10.0, 100.0, 45.9)

# ref: (x, y, rotation, side)   side 'F' = top, 'B' = bottom
FIXED = {
    # mounting holes: H1-H4 board, H5-H8 lid
    'H1': (4, 4, 0, 'F'), 'H2': (96, 4, 0, 'F'), 'H3': (96, 96, 0, 'F'), 'H4': (4, 80, 0, 'F'),
    'H5': (31, 25, 0, 'F'), 'H6': (47, 25, 0, 'F'), 'H7': (47, 55, 0, 'F'), 'H8': (31, 55, 0, 'F'),
    # field wiring, bottom edge (body front flush with the edge)
    'J101': (12.1, 10.0, 0, 'F'), 'J501': (27.3, 10.0, 0, 'F'), 'J502': (52.7, 10.0, 0, 'F'),
    'J504': (77.1, 8.0, 0, 'F'),
    # right edge
    'J503': (92.0, 20.0, 90, 'F'), 'J603': (96.9, 50.0, 90, 'F'), 'J301': (97.46, 62.0, 0, 'F'),
    # top edge
    'J403': (86.4, 82.74, 180, 'F'), 'J402': (64.0, 91.3, 180, 'F'), 'J401': (41.0, 96.35, 180, 'F'),
    'AE201': (7.5, 93.5, 0, 'F'),
    # ICs and other large parts
    'U201': (30.0, 84.0, 0, 'F'),
    # ESP32-S3 crystal, hand-placed: XTAL_N runs straight up from pin 53 past the crystal to pad 3 and C212,
    # XTAL_P goes from pin 54 through L202 (below the crystal) to pad 1 and C211. Pins 55/56 share one via under L202.
    'Y201': (26.5, 91.95, 0, 'F'),
    'L202': (26.6, 89.5, 180, 'F'), 'C211': (23.6, 91.875, 90, 'F'), 'C212': (28.6, 95.2, 90, 'F'),
    'TP203': (30.6, 96.8, 0, 'F'), 'TP202': (33.2, 96.8, 0, 'F'),
    'U402': (63.0, 76.5, 180, 'F'),
    'Y401': (52.5, 75.0, 90, 'F'),
    'U301': (58.5, 62.0, 270, 'F'),
    'Y301': (55.0, 67.0, 0, 'F'),
    'U302': (82.2, 62.0, 0, 'F'),
    # hand-placed next to the pin they serve (kept out of the escape ring otherwise)
    'L301': (54.1, 62.25, 180, 'F'),     # SX1262 DC-DC inductor, pad 1 straight across from DCC_SW (pin 9), courtyard clear of U301
    'R303': (83.9, 59.1, 90, 'F'),       # RF switch CTRL resistor, pad 2 just below CTRL (pin 4), courtyard clear of U302
    # LoRa receive: L308 across RFI_P / RFI_N, C313 on RFI_N, C312 in series to the switch, C321 (NP) shunt
    'L308': (62.635, 60.3, 0, 'F'), 'C313': (64.92, 59.525, 270, 'F'),
    'C312': (64.175, 57.0, 180, 'F'), 'C321': (66.45, 56.225, 270, 'F'),
    # PA regulator output decoupling, on the VR_PA run to the choke
    'C307': (62.7, 65.095, 90, 'F'), 'C319': (64.2, 65.095, 90, 'F'),
    'U502': (73.0, 28.0, 0, 'F'),
    'U501': (37.0, 16.5, 0, 'F'),
    'U503': (62.0, 16.5, 0, 'F'),
    'J601': (35.5, 48.0, 0, 'F'), 'J602': (58.36, 48.0, 0, 'F'),
    'J604': (62.0, 49.0, 90, 'F'),
    # power: 24 V input and eFuse. VIN_RAW enters at J101 pin 1, the eFuse output leaves on its left side.
    'D102': (14.8, 15.6, 0, 'F'), 'C113': (8.3, 15.6, 180, 'F'),
    'U103': (10.5, 22.6, 180, 'F'),
    'D101': (3.3, 17.5, 270, 'F'),
    # 5 V buck: input capacitors at VIN, catch diode and inductor on the switch pin, output capacitors after the inductor
    'C102': (3.4, 29.3, 90, 'F'), 'C101': (3.4, 34.8, 270, 'F'),
    'U101': (9.0, 34.5, 0, 'F'),
    'D103': (18.4, 35.5, 0, 'F'),
    'L101': (17.6, 43.5, 0, 'F'),
    'C105': (26.0, 46.0, 0, 'F'), 'C106': (26.0, 42.5, 0, 'F'), 'C107': (26.0, 39.0, 0, 'F'),
    # 3.3 V buck
    'U102': (8.0, 53.5, 180, 'F'),
    'L102': (14.0, 54.4, 0, 'F'),
    'C111': (18.8, 55.6, 0, 'F'), 'C112': (18.8, 53.2, 0, 'F'),
    # user interface
    'SW202': (50.9, 96.0, 0, 'F'), 'SW201': (50.9, 88.5, 0, 'F'),
    'D202': (47.5, 82.0, 0, 'F'),
    # ground test points near the corners
    'TP104': (4.0, 10.5, 0, 'F'), 'TP105': (90.3, 3.6, 90, 'F'), 'TP106': (96.0, 89.5, 0, 'F'), 'TP107': (4.0, 73.0, 0, 'F'),
}

# Pogo pads on the bottom: two rows of five on a 2.54 mm grid, between the mikroBUS rows.
POGO = ['TP611', 'TP612', 'TP613', 'TP614', 'TP615', 'TP616', 'TP617', 'TP618', 'TP619', 'TP620']
POGO_START, POGO_PITCH, POGO_PER_ROW = (41.92, 40.27), 2.54, 5

# RF chains: series parts in a line, shunt parts hanging off the line.
# ('S', ref) series part, ('U', ref) shunt above the line, ('D', ref) shunt below,
# ('P', ref) part in parallel with the series part before it, placed below the line.
# start = (x, y) of the first node, direction = +1 to the right, -1 to the left.
CHAIN_GAP = 1.5               # spacing from a part's pad to the next part's pad along the line
# start = (x, y) of the first pad on the line, or (x, ('pad', ref, number)) to take y from a pad.
CHAINS = [
    # 2.4 GHz: ESP32-S3 pin 1 -> chip match -> selector -> antenna match -> feed
    dict(start=(24.9, ('pad', 'U201', '1')), direction=-1,
         parts=[('D', 'C213'), ('S', 'L203'), ('U', 'C214'), ('S', 'R203'),
                ('U', 'C215'), ('S', 'L204'), ('U', 'C216'), ('D', 'D201')]),
    # LoRa transmit, on the RFO pin's row: 0R link -> PA choke node -> L304 with C320 across -> C311 -> L305 -> switch RF1.
    # Lower-case kinds share the node of the part before them.
    dict(start=(64.4, 62.75), direction=+1,
         parts=[('S', 'L303'), ('U', 'L302', '2'), ('d', 'C308'), ('S', 'L304'), ('P', 'C320'), ('D', 'C309'),
                ('S', 'C311'), ('S', 'L305'), ('D', 'C310')]),
    # LoRa antenna port: switch common -> DC block -> match -> SMA
    dict(start=(84.8, 62.0), direction=+1, parts=[('S', 'C316'), ('U', 'C317'), ('S', 'L309'), ('U', 'C318')]),
]
# R204 shares R203's RF_50 pad and drops to the U.FL.
SHARED_PAD = [dict(part='R204', with_part='R203', side='D')]

# Parts that may be changed by hand get this much clear space on each side (mm).
CLEAR_HAND, CLEAR_NORMAL = 0.5, 0.15

# ---------------------------------------------------------------- stackup and rules
# JLC04161H-7628, 1.6 mm. Starting values: confirm against the JLC impedance calculator before ordering.
STACKUP = [
    ('F.Cu', 'copper', 0.035, None, None),
    ('dielectric 1', 'prepreg', 0.2104, '7628', 4.4),
    ('In1.Cu', 'copper', 0.0152, None, None),
    ('dielectric 2', 'core', 1.065, 'FR4', 4.6),
    ('In2.Cu', 'copper', 0.0152, None, None),
    ('dielectric 3', 'prepreg', 0.2104, '7628', 4.4),
    ('B.Cu', 'copper', 0.035, None, None),
]

# Board-wide fab minimums: JLCPCB 4-layer, 1 oz outer, standard price
# (jlcpcb.com/capabilities/pcb-capabilities, read 2026-12-19). Values
# with margin over JLC's absolute limits. These go in the project file;
# per-object JLC checks are in the custom rules file.
FAB_RULES = {
    'min_clearance': 0.127,             # JLC 0.09
    'min_track_width': 0.127,           # JLC 0.09
    'min_via_diameter': 0.45,           # smaller costs extra
    'min_through_hole_diameter': 0.2,   # 0.2 drill is standard price with a pad of 0.45 or more
    'min_via_annular_width': 0.125,     # 0.45 pad on a 0.2 drill
    'min_hole_clearance': 0.2,          # via hole to track
    'min_hole_to_hole': 0.25,           # JLC via to via 0.2
    'min_copper_edge_clearance': 0.3,   # JLC 0.2 to a routed edge
    'min_text_height': 1.0,             # JLC silk text
    'min_text_thickness': 0.15,         # JLC silk line
    'min_microvia_diameter': 0.25,
    'min_microvia_drill': 0.15,
}
SOLDER_MASK_MIN_WIDTH = 0.1             # mask bridge, green
# (ref, pad, width, height): the TI antenna's ground pad is 0.9 x 0.5 with a
# 0.3 drill, a 0.1 mm ring; 0.6 high gives JLC's 0.15 mm.
# Fine-pitch ICs: auto-placed parts stay this far outside the courtyard
# (mm) so escape.py can drop a stub and via beside every signal pin.
ESCAPE_RING = {'U201': 2.6, 'U301': 2.2, 'U402': 2.2}
ESCAPE_ICS = list(ESCAPE_RING)
PAD_RESIZE = [('AE201', '2', 0.9, 0.6)]

# name: (track width, clearance, via diameter, via drill, diff pair width, diff pair gap)
NETCLASSES = {
    'Default': (0.15, 0.15, 0.6, 0.3, 0.20, 0.20),   # 0.15 lets signals escape the 0.4 mm QFN pins
    'GND':     (0.25, 0.15, 0.6, 0.3, 0.20, 0.20),
    'Power':   (0.30, 0.15, 0.6, 0.3, 0.20, 0.20),
    'HV24':    (0.50, 0.25, 0.6, 0.3, 0.20, 0.20),
    'RF50':    (0.35, 0.20, 0.6, 0.3, 0.20, 0.20),     # 50 ohm microstrip, L1 over L2
    'USB90':   (0.25, 0.20, 0.6, 0.3, 0.25, 0.20),     # placeholder pair geometry
    'ETH100':  (0.20, 0.20, 0.6, 0.3, 0.20, 0.20),     # placeholder pair geometry
    'ISO':     (0.25, 0.15, 0.6, 0.3, 0.20, 0.20),
}
# Net class membership by part pin, because most nets have generated names.
CLASS_PINS = {
    'RF50': [('U201', '1'), ('AE201', '1'), ('J201', '1'), ('J301', '1'), ('U302', '1'), ('U302', '3'), ('U302', '5'),
             ('U301', '21'), ('U301', '22'), ('U301', '23'),
             ('L203', '1'), ('L203', '2'), ('R203', '1'), ('R203', '2'), ('L204', '1'), ('L204', '2'),
             ('L303', '1'), ('L303', '2'), ('L304', '1'), ('L304', '2'), ('L305', '1'), ('L305', '2'),
             ('C311', '1'), ('C311', '2'), ('C312', '1'), ('C312', '2'),
             ('C316', '1'), ('C316', '2'), ('L309', '1'), ('L309', '2')],
    'HV24': [('J101', '1'), ('U103', '15')],
    'Power': [('U101', '8'), ('U102', '3'), ('U102', '4'), ('U102', '5'), ('L102', '2'), ('L301', '1'), ('L301', '2'),
              ('FB301', '2'), ('FB401', '2'), ('L201', '2'), ('J401', 'A4'), ('U301', '24')],
    'USB90': [('J401', 'A6'), ('J401', 'A7'), ('U201', '25'), ('U201', '26')],
    'ETH100': [('U402', '1'), ('U402', '2'), ('U402', '5'), ('U402', '6'), ('J403', '1'), ('J403', '2'), ('J403', '3'), ('J403', '6')],
}
CLASS_NETS = {'GND': ['GND'], 'Power': ['+5V', '+3V3', '+3V3_LORA'], 'HV24': ['+24V']}

# Copper zones. layer, net, priority, polygon [(x, y), ...]. Net None = rule area with no copper.
_B = (0.0, 0.0, BOARD_W, BOARD_H)
_GND_POLY = [(0, 0), (100, 0), (100, ISO_CLEAR[1]), (ISO_CLEAR[0], ISO_CLEAR[1]), (ISO_CLEAR[0], ISO_CLEAR[3]),
             (100, ISO_CLEAR[3]), (100, 100), (0, 100)]
def _rect(r):
    return [(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])]
ZONES = [
    ('F.Cu', 'GND', 0, _GND_POLY), ('In1.Cu', 'GND', 0, _GND_POLY), ('B.Cu', 'GND', 0, _GND_POLY),
    ('In2.Cu', '+3V3', 0, _GND_POLY),
    ('In2.Cu', '+5V', 2, _rect((1.0, 37.5, 30.0, 58.5))),
    # ground on L3 under the two RF sections and the crystals
    ('In2.Cu', 'GND', 3, _rect((0.0, 80.0, 25.5, 100.0))),
    ('In2.Cu', 'GND', 3, _rect((53.0, 56.0, 100.0, 69.0))),
    # isolated side: ISO_GND on L1, L2 and L4, VISO on L3
    ('F.Cu', 'ISO_GND', 1, _rect(ISO_COPPER)), ('In1.Cu', 'ISO_GND', 1, _rect(ISO_COPPER)),
    ('B.Cu', 'ISO_GND', 1, _rect(ISO_COPPER)), ('In2.Cu', 'VISO', 1, _rect(ISO_COPPER)),
]
# eFuse RTN: heat-spreading patch on L4 under U103. RTN never joins GND.
RTN_PATCH = dict(part='U103', pad='17', layer='B.Cu', size=(7.0, 6.0))
KEEPOUTS = [dict(name='antenna', rect=ANT_KEEPOUT)]
ZONE_CLEARANCE, ZONE_MIN_WIDTH = 0.25, 0.2
PARALLEL_OFFSET = 1.75        # centre distance between a series part and the part across it
PARALLEL_SIDE = +1            # +1 = above the line

# Footprints replaced on the board (schematic field to follow): ref -> (library, name)
# U103: the KiCad "ThermalVias" variant uses 0.2 mm drills; the board adds its own 0.3 mm vias instead.
FP_OVERRIDE = {'U103': ('Package_SO', 'HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm')}
THERMAL_VIAS = {'U103': dict(pad='17', grid=(3, 2), pitch=(1.4, 1.5), drill=0.3, size=0.6)}
# Neck-down where a 50 ohm track meets a fine-pitch IC pin: (ref, pad, width, length)
RF_NECK = [('U201', '1', 0.2, 0.8), ('U301', '23', 0.25, 0.6)]
# Parts whose pads are meant to reach the board edge
EDGE_PARTS = ['J301']

# Hand-drawn RF links: list of (width, [points]). A point is (x, y) or ('pad', ref, number).
RF_LINES = [
    # VR_PA -> decoupling -> PA choke
    (0.25, [('pad', 'U301', '24'), (60.95, 63.25), (61.3, 63.6)]),
    (0.40, [(61.3, 63.6), (62.02, 64.32), ('pad', 'L302', '1')]),
    # receive: RFI_P and RFI_N down to L308, then C313 on RFI_N and C312 on RFI_P
    (0.25, [('pad', 'U301', '21'), (61.85, 61.75), ('pad', 'L308', '1')]),
    (0.35, [('pad', 'L308', '1'), (61.85, 57.0), ('pad', 'C312', '2')]),
    (0.25, [('pad', 'U301', '22'), (63.42, 62.25), ('pad', 'L308', '2')]),
    # switch side: TX filter output to RF1, receive line to RF2
    (0.35, [('pad', 'C310', '1'), (80.27, 62.75), (80.67, 63.15), ('pad', 'U302', '1')]),
    (0.35, [('pad', 'C321', '1'), (80.8, 57.0), (80.8, 61.35), ('pad', 'U302', '3')]),
    # ESP32-S3 crystal (see FIXED)
    (0.2, [('pad', 'U201', '53'), (28.6, 92.8), ('pad', 'Y201', '3')]),
    (0.2, [(28.6, 92.8), ('pad', 'C212', '1')]),
    (0.2, [('pad', 'U201', '54'), (28.2, 89.5), ('pad', 'L202', '1')]),
    (0.2, [('pad', 'L202', '2'), (25.4, 89.925), ('pad', 'Y201', '1')]),
    (0.2, [('pad', 'Y201', '1'), ('pad', 'C211', '1')]),
    # 2.4 GHz conducted test path: R204 -> U.FL
    (0.35, [('pad', 'R204', '2'), ('pad', 'J201', '1')]),
]
# GND vias at the ground pad of every part in these lists, and a via fence along RF50 tracks
STITCH_PARTS_PREFIX = ('C2', 'C3', 'D201', 'J201', 'J301', 'U302', 'U301', 'U201', 'L306')
FENCE_PITCH, FENCE_OFFSET = 1.6, 0.95
SHARED_NODE_OFFSET = 1.5     # a second shunt on one node sits this far off the line
# Areas kept free of automatically placed parts (x0, y0, x1, y1): planned RF tracks
RESERVE = [(60.4, 62.2, 64.4, 63.3), (22.7, 88.4, 29.4, 96.8)]

# Fan-out: plane nets get a via next to each SMD pad, so the router only handles signals.
# net: (plane layer, track width)
FANOUT = {'GND': ('In1.Cu', 0.3), 'ISO_GND': ('In1.Cu', 0.3), '+3V3': ('In2.Cu', 0.3), '+5V': ('In2.Cu', 0.4), 'VISO': ('In2.Cu', 0.3)}
# Via arrays in exposed pads: ref: (pad, columns, rows, pitch)
EP_VIAS = {'U201': ('57', 3, 3, 1.2), 'U301': ('25', 2, 2, 1.0)}
NO_FANOUT = ['J402']           # pads inside the card connector's keep-out are left to the router

# Hand routing applied after the autorouter and finish.py (see handfix.py).
HAND_ROUTES = [
    # (filled in per routing run when a connection needs a hand-drawn fix; see README)
]
