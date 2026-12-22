"""Placement and wiring for each sheet. Coordinates are in units of 2.54 mm."""
u = 2.54
def U_(*v): return tuple(x * u for x in v)

import math
def tw(cv, ref):
    """Width in grid units that a hanging part needs (body + its text)."""
    return max(4, math.ceil((3.5 + 1.22 * max(len(ref), len(cv.parts[ref].value))) / u) + 1)

def shunts(cv, refs, x, y, top, step=None):
    """Vertical parts hanging from a rail at height y, first one at x. Returns x after the last."""
    for r in refs:
        cv.two(r, x * u, y * u, 'v', first=top)
        x += step or tw(cv, r)
    return x

def stack(cv, refs, x, y, net):
    """Parts in series going down from node (x, y); `net` is the net at the top. Returns y below the last."""
    for r in refs:
        p = cv.parts[r]
        cv.two(r, x * u, y * u, 'v', first=net)
        net = [n for n in p.nets.values() if n != net][0]
        y += cv.vlen(r)
    return y

def tp(cv, ref, x, y):
    """Test point standing on node (x, y) with one grid square of wire."""
    cv.place(ref, x * u, (y - 1) * u)
    cv.wire(pt(x, y), pt(x, y - 1))

def pt(x, y): return (x * u, y * u)

# ============================================================== POWER
def power(cv):
    # ---- 24 V input
    X, Y = 12, 22
    cv.box('24 V input: eFuse (reverse polarity, over/undervoltage, current limit) and surge clamp',
           'U103 replaces a fuse and series diode: survives -60 V reversed input, cuts off above 33 V and below 15 V (UVLO and OVP tied to RTN = internal thresholds), '
           'limits at 1.5 A (R113 = 12 / I in kohm), ramps the output in about 5 ms (C114) and retries by itself after a fault.\n'
           'RTN is the eFuse reference: its own copper island under U103, NOT connected to GND. R114 not fitted = circuit breaker; fitted = constant current limiting. '
           'D102 is bidirectional so a reversed supply does not conduct. CHECK footprint against the TI PWP land pattern.')
    cv.place('J101', X * u, Y * u, mirror=True)
    cv.wire(('J101', 2), pt(X + 3, Y + 1), pt(X + 3, Y + 6))
    cv.power('GND', pt(X + 3, Y + 6))
    cv.wire(pt(X + 3, Y + 4), pt(X + 5, Y + 4)); cv.flag(pt(X + 5, Y + 4))
    xn = shunts(cv, ['D102', 'C113'], X + 9, Y, 'VIN_RAW')
    cv.flag(pt(X + 6, Y))
    ux, uy = xn + 16, Y + 4
    cv.place('U103', (ux + 0.5) * u, uy * u, ref_at=((ux - 4) * u, (uy - 7.1) * u), val_at=((ux - 4) * u, (uy - 6.1) * u))
    pl, pr = ux - 5, ux + 6          # left and right pin columns
    cv.wire(('J101', 1), ('U103', 1))
    cv.wire(('U103', 2), pt(pl - 1, Y + 1), pt(pl - 1, Y))
    # RTN island: UVLO, OVP, RTN pins and the setting parts
    rr = uy + 8
    cv.wire(('U103', 3), pt(pl - 9, uy - 1), pt(pl - 9, rr), pt(pr + 8, rr))
    cv.wire(('U103', 5), pt(pl - 9, uy))
    cv.wire(('U103', 8), pt(pl - 1, uy + 3), pt(pl - 1, rr))
    cv.wire(('U103', 17), pt(pl - 1, uy + 4))
    cv.wire(('U103', 6), pt(pl - 3, uy + 1))
    hang(cv, 'R114', pl - 3, uy + 1, 'EFUSE_MODE', left=True); cv.wire(pt(pl - 3, uy + 6), pt(pl - 3, rr))
    cv.wire(('U103', 11), pt(pr + 8, uy + 1))
    hang(cv, 'R113', pr + 8, uy + 1, 'EFUSE_ILIM'); cv.wire(pt(pr + 8, uy + 6), pt(pr + 8, rr))
    cv.wire(('U103', 12), pt(pr + 3, uy + 2))
    hang(cv, 'C114', pr + 3, uy + 2, 'EFUSE_DVDT'); cv.wire(pt(pr + 3, uy + 7), pt(pr + 3, rr))
    cv.wire(('U103', 9), pt(pr + 1, uy + 4), pt(pr + 1, uy + 5)); cv.power('GND', pt(pr + 1, uy + 5))
    # output
    cv.wire(('U103', 15), pt(pr + 1, Y + 1), pt(pr + 1, Y))
    xn = shunts(cv, ['D101', 'C101', 'C102', 'C103'], pr + 10, Y, '+24V')
    stack(cv, ['R110', 'D104'], xn, Y, '+24V')
    tp(cv, 'TP101', xn + 6, Y)
    cv.wire(('U103', 16), pt(xn + 11, Y), pt(xn + 11, Y - 2))
    cv.power('+24V', pt(xn + 11, Y - 2))

    # ---- 5 V buck
    cx, cy = 26, 58
    cv.box('5 V buck: TPS54360B (60 V, 3.5 A), 500 kHz',
           'FB 0.8 V -> 5.0 V. UVLO on at about 9 V, off at about 8 V.\nR115 is the rail isolation link (2512): lift it to split the buck from the +5V rail, inject at TP102.\nCHECK: compensation R104/C108/C109 against the TPS54360B datasheet design example.')
    cv.place('U101', cx * u, cy * u, ref_at=((cx - 3) * u, (cy - 5.9) * u), val_at=((cx - 3) * u, (cy - 4.9) * u))
    xl = cx - 18
    ey = cv.P('U101', 3)[1] / u          # EN row
    vy = cv.P('U101', 2)[1] / u          # VIN row
    assert ey - vy == 5, (ey, vy)
    rise(cv, 'R105', xl, ey, 'BUCK5_EN'); hang(cv, 'R106', xl, ey, 'BUCK5_EN')
    cv.wire(('U101', 3), pt(xl, ey))
    cv.wire(('U101', 2), pt(xl, vy), pt(xl, vy - 2)); cv.power('+24V', pt(xl, vy - 2))
    cv.two('R101', (cx - 9) * u, cy * u, 'h', first='GND')
    cv.wire(pt(cx - 6, cy), ('U101', 4))
    cv.wire(pt(cx - 9, cy), pt(cx - 11, cy), pt(cx - 11, cy + 1))
    cv.power('GND', pt(cx - 11, cy + 1))
    # boot cap and switch node
    cv.two('C104', (cx + 6) * u, (cy - 2) * u, 'h', first='BUCK5_BOOT')
    cv.wire(('U101', 1), pt(cx + 6, cy - 2))
    cv.wire(pt(cx + 9, cy - 2), pt(cx + 10, cy - 2), pt(cx + 10, cy))
    cv.wire(('U101', 8), pt(cx + 20, cy))
    hang(cv, 'D103', cx + 13, cy, 'BUCK5_SW')
    cv.two('L101', (cx + 20) * u, cy * u, 'h', first='BUCK5_SW')
    shunts(cv, ['C105', 'C106', 'C107'], cx + 27, cy, '+5V_BUCK')
    xd = cx + 55
    stack(cv, ['R102', 'R103'], xd, cy, '+5V_BUCK')
    fb = cy + 22
    cv.wire(('U101', 5), pt(cx + 5, cy + 3), pt(cx + 5, fb), pt(xd - 3, fb), pt(xd - 3, cy + 5), pt(xd, cy + 5))
    # isolation link, then the rail: LED, bench injection point, power symbol
    cv.wire(pt(cx + 23, cy), pt(xd + 4, cy))
    cv.two('R115', (xd + 4) * u, cy * u, 'h', first='+5V_BUCK').above = True
    cv.flag(pt(xd + 9, cy))
    stack(cv, ['R111', 'D105'], xd + 13, cy, '+5V')
    tp(cv, 'TP102', xd + 20, cy)
    cv.wire(pt(xd + 7, cy), pt(xd + 25, cy), pt(xd + 25, cy - 2))
    cv.power('+5V', pt(xd + 25, cy - 2))
    # compensation
    cv.wire(('U101', 6), pt(cx + 8, cy + 1), pt(cx + 8, cy + 8))
    hang(cv, 'C109', cx + 8, cy + 8, 'BUCK5_COMP')
    cv.wire(pt(cx + 8, cy + 8), pt(cx + 17, cy + 8))
    stack(cv, ['R104', 'C108'], cx + 17, cy + 8, 'BUCK5_COMP')

    # ---- 3.3 V buck
    cx, cy = 26, 96
    cv.box('3.3 V buck: TLV62569 (2 A), 1.5 MHz', 'FB 0.6 V -> 3.32 V.\nR116 is the rail isolation link (2512): lift it to split the buck from the +3V3 rail, inject at TP103.')
    cv.place('U102', cx * u, cy * u, ref_at=((cx - 3) * u, (cy - 5.3) * u), val_at=((cx - 3) * u, (cy - 4.3) * u))
    vin = cv.P('U102', 4)  # (cx-3, cy-1)
    cv.wire(vin, pt(cx - 19, cy - 1), pt(cx - 19, cy - 3))
    cv.power('+5V', pt(cx - 19, cy - 3))
    hang(cv, 'C110', cx - 16, cy - 1, '+5V')
    # EN pulled to VIN through R107
    hang(cv, 'R107', cx - 7, cy - 1, '+5V', left=True)
    cv.wire(pt(cx - 7, cy + 4), pt(cx - 5, cy + 4), pt(cx - 5, cy), ('U102', 1))
    sw = cv.P('U102', 3)
    cv.two('L102', (cx + 6) * u, (cy - 1) * u, 'h', first='BUCK3_SW').above = True
    cv.wire(sw, pt(cx + 6, cy - 1))
    shunts(cv, ['C111', 'C112'], cx + 16, cy - 1, '+3V3_BUCK')
    xd = cx + 32
    stack(cv, ['R108', 'R109'], xd, cy - 1, '+3V3_BUCK')
    cv.wire(('U102', 5), pt(cx + 5, cy), pt(cx + 5, cy + 12), pt(xd - 3, cy + 12), pt(xd - 3, cy + 4), pt(xd, cy + 4))
    cv.wire(pt(cx + 9, cy - 1), pt(xd + 4, cy - 1))
    cv.two('R116', (xd + 4) * u, (cy - 1) * u, 'h', first='+3V3_BUCK').above = True
    cv.flag(pt(xd + 9, cy - 1))
    stack(cv, ['R112', 'D106'], xd + 13, cy - 1, '+3V3')
    tp(cv, 'TP103', xd + 20, cy - 1)
    cv.wire(pt(xd + 7, cy - 1), pt(xd + 25, cy - 1), pt(xd + 25, cy - 3))
    cv.power('+3V3', pt(xd + 25, cy - 3))

    # ---- ground test points and mounting holes
    cv.box('Ground test points (one per corner)')
    for i, r in enumerate(['TP104', 'TP105', 'TP106', 'TP107']):
        tp(cv, r, 112 + i * 8, 24)
    cv.wire(pt(112, 24), pt(136, 24))
    cv.wire(pt(112, 24), pt(112, 26))
    cv.power('GND', pt(112, 26))
    cv.box('Mounting holes', 'H1-H4 mount the board. H5-H8 are a separate set for an enclosure lid.')
    for i in range(8):
        cv.place(f'H{i+1}', (112 + (i % 4) * 11) * u, (36 + (i // 4) * 7) * u)
power.tree = ('col', [0, ('row', [1, 4]), ('row', [2, ('col', [3, 'TB'])])])


# ---------------------------------------------------------------- helpers
def hang(cv, ref, x, y, net=None, left=False):
    """Part hanging below node (x, y). net = the net at the node (default: its non-ground pin)."""
    p = cv.parts[ref]
    if net is None:
        net = [n for n in p.nets.values() if n not in ('GND', 'ISO_GND')][0]
    return cv.two(ref, x * u, y * u, 'v', first=net, left=left)

def rise(cv, ref, x, y, net, left=False):
    """Part standing above node (x, y); `net` is the net at the node (bottom)."""
    p = cv.parts[ref]
    other = [n for n in p.nets.values() if n != net][0]
    return cv.two(ref, x * u, (y - cv.vlen(ref)) * u, 'v', first=other, left=left)

def ser(cv, ref, x, y, net, d=1):
    """Series part with its `net` end at (x, y), extending right (d=1) or left (d=-1).
    Returns the far end as grid coordinates."""
    p = cv.parts[ref]
    other = [n for n in p.nets.values() if n != net][0]
    if d == 1:
        cv.two(ref, x * u, y * u, 'h', first=net)
    else:
        cv.two(ref, x * u, y * u, 'h', first=other)
        dx = x * u - cv.end(ref, net)[0]
        del cv.placed[ref]
        cv.two(ref, x * u + dx, y * u, 'h', first=other)
    e = cv.end(ref, other)
    return (e[0] / u, e[1] / u)

def lab(cv, net, x, y, d='right'):
    cv.label(net, pt(x, y), d)

def lw(net):
    """Width of a label in grid units."""
    return math.ceil((len(net) * 1.22 + 4) / u)

def pullups(cv, x, y, items, supply='+3V3'):
    """Row of pull-up resistors: supply on top at height y, label on the bottom end."""
    for ref in items:
        net = [n for n in cv.parts[ref].nets.values() if n != supply][0]
        cv.two(ref, x * u, y * u, 'v', first=supply, left=True)
        cv.wire(pt(x, y + 5), pt(x + 1, y + 5))
        lab(cv, net, x + 1, y + 5)
        x += lw(net) + 5
    return x

def testpoints(cv, x, y, refs):
    """Row of test points, each on a labelled or power stub."""
    from wgen import POWER, GROUND_NETS
    for ref in refs:
        net = cv.parts[ref].nets['1']
        cv.place(ref, x * u, y * u)
        if net in GROUND_NETS:
            cv.wire(pt(x, y), pt(x, y + 1)); cv.power(net, pt(x, y + 1))
            x += 7
        elif net in POWER:
            cv.wire(pt(x, y), pt(x, y + 1), pt(x + 2, y + 1)); cv.power(net, pt(x + 2, y + 1), 'right')
            x += 9
        else:
            cv.wire(pt(x, y), pt(x, y + 1), pt(x + 1, y + 1))
            lab(cv, net, x + 1, y + 1)
            x += max(lw(net) + 3, 8)
    return x

def rail(cv, refs, x, y, net, sym_at='left'):
    """Decoupling rail: caps hanging from a line at y starting at x; power symbol at one end."""
    x2 = shunts(cv, refs, x + 2, y, net)
    last = cv.end(refs[-1], net)
    cv.wire(pt(x, y), last)
    return x2


# ============================================================== MCU
def mcu(cv):
    cx, cy = 50, 60
    cv.box('ESP32-S3FN8 (8 MB flash in package), 40 MHz crystal, 2.4 GHz RF path',
           'GPIO map: docs/pinmap.md. Pins 30-35 go to the in-package flash and stay unconnected.\n'
           'RF: 50 ohm microstrip on L1 over solid L2 ground. Matching parts are 0603. Start with series parts 0R and shunt parts not fitted, then tune on the VNA.\n'
           'Fit R203 for the PCB antenna, or R204 instead for conducted tests on J201. CHECK supply filter against the Espressif reference schematic.')
    cv.place('U201', cx * u, cy * u)
    T = cy - 15  # top pin row
    # +3V3 pins: 55 (cx-2), 20 (cx), 46 (cx+2)
    cv.wire(('U201', 55), pt(cx - 2, T - 1), pt(cx - 6, T - 1), pt(cx - 6, T - 2)); cv.power('+3V3', pt(cx - 6, T - 2))
    cv.wire(('U201', 20), pt(cx, T - 4)); cv.power('+3V3', pt(cx, T - 4))
    cv.wire(('U201', 46), pt(cx + 2, T - 1), pt(cx + 6, T - 1), pt(cx + 6, T - 2)); cv.power('+3V3', pt(cx + 6, T - 2))
    # RF supply: pin 2 through L201 from +3V3, C201/C202
    R = T - 11
    cv.wire(('U201', 2), pt(cx - 1, R), pt(cx - 17, R))
    hang(cv, 'C202', cx - 7, R); hang(cv, 'C201', cx - 13, R)
    e = ser(cv, 'L201', cx - 17, R, 'VDD3P3_RF', -1)
    cv.wire(pt(*e), pt(e[0] - 1, R), pt(e[0] - 1, R - 1)); cv.power('+3V3', pt(e[0] - 1, R - 1))
    cv.flag(pt(cx - 4, R))
    # VDD_SPI: decoupling only
    cv.wire(('U201', 29), pt(cx + 1, R), pt(cx + 13, R))
    hang(cv, 'C208', cx + 7, R); hang(cv, 'C207', cx + 13, R)
    cv.flag(pt(cx + 4, R))
    # crystal
    yp, yn = cy + 11, cy + 12
    xc = cx - 28
    e = ser(cv, 'L202', cx - 15, yp, 'XTAL_P', -1)
    cv.wire(('U201', 54), pt(cx - 15, yp))
    yx = cy + 17
    cv.place('Y201', xc * u, yx * u, ref_at=((xc - 4) * u, (yx - 3.2) * u), val_at=((xc + 1.2) * u, (yx + 2.6) * u))
    cv.wire(pt(*e), pt(xc - 5, yp), pt(xc - 5, yx), ('Y201', 1))
    cv.wire(('U201', 53), pt(cx - 12, yn), pt(cx - 12, yx), ('Y201', 3))
    hang(cv, 'C211', xc - 5, yx); hang(cv, 'C212', cx - 18, yx)
    # RF chain
    yr = cy + 12
    x = cx + 13
    hang(cv, 'C213', x, yr)
    e = ser(cv, 'L203', x + 7, yr, 'RF_CHIP')
    cv.wire(('U201', 1), pt(x + 7, yr))
    x = e[0] + 2
    hang(cv, 'C214', x, yr)
    xs = x + 7                      # RF_50 split node
    cv.wire(pt(*e), pt(xs + 2, yr))
    e = ser(cv, 'R203', xs + 2, yr, 'RF_50')
    cv.wire(pt(xs, yr), pt(xs, yr + 9), pt(xs + 2, yr + 9))
    e2 = ser(cv, 'R204', xs + 2, yr + 9, 'RF_50')
    cv.place('J201', (e2[0] + 5) * u, (yr + 9) * u, ref_at=((e2[0] + 4) * u, (yr + 6.8) * u), val_at=((e2[0] + 6.5) * u, (yr + 9.4) * u))
    cv.wire(pt(*e2), ('J201', 1))
    x = e[0] + 2
    hang(cv, 'C215', x, yr)
    e3 = ser(cv, 'L204', x + 7, yr, 'RF_ANT_M')
    cv.wire(pt(*e), pt(x + 7, yr))
    x = e3[0] + 2
    hang(cv, 'C216', x, yr)
    hang(cv, 'D201', x + 7, yr)
    xa = x + 16
    cv.place('AE201', xa * u, (yr - 3) * u, ref_at=((xa + 1.5) * u, (yr - 4.5) * u))
    cv.wire(pt(*e3), pt(xa, yr), ('AE201', 1))

    # ---- right column blocks
    bx = 126
    cv.box('Reset and boot buttons')
    y = 42
    lab(cv, 'EN', bx + 2, y, 'left')
    cv.wire(pt(bx + 2, y), pt(bx + 14, y))
    rise(cv, 'R201', bx + 5, y, 'EN'); hang(cv, 'C210', bx + 8, y); hang(cv, 'SW201', bx + 14, y, 'EN')
    lab(cv, 'BOOT', bx + 24, y, 'left')
    cv.wire(pt(bx + 24, y), pt(bx + 32, y))
    rise(cv, 'R202', bx + 27, y, 'BOOT'); hang(cv, 'SW202', bx + 32, y, 'BOOT')

    cv.box('+3V3 decoupling (at pins 20, 46, 55) and I2C pull-ups')
    y = 60
    x2 = shunts(cv, ['C209', 'C203', 'C204', 'C205', 'C206'], bx + 2, y, '+3V3', 5)
    cv.wire(pt(bx, y), cv.end('C206', '+3V3')); cv.wire(pt(bx, y), pt(bx, y - 1)); cv.power('+3V3', pt(bx, y - 1))
    pullups(cv, x2 + 4, y, ['R205', 'R206'])

    cv.box('Status LED (addressable RGB, 5 V with level shift)')
    ux, uy = bx + 13, 89
    cv.place('U202', ux * u, uy * u, ref_at=((ux + 2) * u, (uy - 2.2) * u), val_at=((ux + 1) * u, (uy + 3.5) * u))
    cv.place('D202', (ux + 16) * u, uy * u, ref_at=((ux + 13) * u, (uy - 2.9) * u), val_at=((ux + 17.6) * u, (uy + 3.3) * u))
    cv.wire(('U202', 4), ('D202', 3))
    cv.wire(('U202', 1), pt(ux, uy - 5), pt(ux + 3, uy - 5)); cv.power('GND', pt(ux + 3, uy - 5), 'right')
    cv.wire(('U202', 5), pt(ux - 2, uy - 5), pt(ux - 15, uy - 5)); hang(cv, 'C217', ux - 15, uy - 5, '+5V')
    cv.wire(pt(ux - 8, uy - 5), pt(ux - 8, uy - 6)); cv.power('+5V', pt(ux - 8, uy - 6))
    p4 = cv.P('D202', 4)
    cv.wire(p4, (p4[0], (uy - 5) * u), pt(ux + 24, uy - 5)); hang(cv, 'C218', ux + 24, uy - 5, '+5V')
    cv.wire(pt(ux + 20, uy - 5), pt(ux + 20, uy - 6)); cv.power('+5V', pt(ux + 20, uy - 6))
    # second status LED, plain, driven high by GPIO48 (also on the expansion header)
    ly = uy + 7
    cv.wire(pt(ux + 4, ly), pt(ux + 6, ly)); lab(cv, 'LED2_IO48', ux + 4, ly, 'left')
    e = ser(cv, 'R207', ux + 6, ly, 'LED2_IO48')
    cv.wire(pt(*e), pt(e[0] + 4, ly))
    e = ser(cv, 'D203', e[0] + 4, ly, 'LED2_A')
    cv.wire(pt(*e), pt(e[0] + 3, ly), pt(e[0] + 3, ly + 1)); cv.power('GND', pt(e[0] + 3, ly + 1))

    cv.box('Spare and strapping pins on pads, probe points')
    testpoints(cv, 10, 100, ['TP201', 'TP202', 'TP203', 'TP204', 'TP205', 'TP206'])


mcu.tree = ('col', [0, ('row', [1, 2, 3]), ('row', [4, 'TB'])])


# ============================================================== LoRa
def lora(cv):
    cx, cy = 56, 58
    cv.box('SX1262, 915 MHz: TCXO, DC-DC, transmit filter, receive balun, RF switch, antenna port')
    cv.place('U301', cx * u, cy * u)
    T = cy - 11
    R = T - 5                       # +3V3_LORA rail
    xl = cx - 36                    # left end of rail
    for pin in (1, 10, 11):
        cv.wire(('U301', pin), (cv.P('U301', pin)[0], R * u))
    cv.wire(pt(xl, R), pt(cx + 2, R))
    for i, c in enumerate(['C303', 'C302', 'C301']):
        hang(cv, c, cx - 8 - i * 6, R)
    e = ser(cv, 'FB301', xl, R, '+3V3_LORA', -1)
    cv.placed['FB301'].above = True
    cv.wire(pt(*e), pt(e[0] - 3, R), pt(e[0] - 3, R - 1)); cv.power('+3V3', pt(e[0] - 3, R - 1))
    cv.flag(pt(cx - 3, R))
    lab(cv, '+3V3_LORA', cx + 2, R)
    cv.wire(pt(cx - 25, R), pt(cx - 25, R - 4), pt(cx - 23, R - 4))
    e = ser(cv, 'R306', cx - 23, R - 4, '+3V3_LORA')
    cv.wire(pt(*e), pt(e[0] + 4, R - 4))
    e = ser(cv, 'D301', e[0] + 4, R - 4, 'LEDLORA_A')
    cv.wire(pt(*e), pt(e[0] + 3, R - 4), pt(e[0] + 3, R - 3)); cv.power('GND', pt(e[0] + 3, R - 3))
    # TCXO
    ty = cy - 6
    tx = cx - 28
    cv.place('Y301', tx * u, (ty + 1) * u, ref_at=((tx - 3.5) * u, (ty - 2.3) * u), val_at=((tx - 3.5) * u, (ty + 4.6) * u))
    e = ser(cv, 'R301', cx - 21, ty, 'LORA_TCXO_OUT')
    cv.wire(('Y301', 3), pt(cx - 21, ty))
    e2 = ser(cv, 'C306', e[0] + 3, ty, 'LORA_TCXO_R')
    cv.wire(pt(*e), pt(e[0] + 3, ty)); cv.wire(pt(*e2), ('U301', 3))
    cv.placed['C306'].above = True
    vx = cv.P('Y301', 4)[0] / u - 3
    cv.wire(('Y301', 4), pt(vx, ty))
    hang(cv, 'C305', vx, ty, left=True)
    rise(cv, 'R305', vx, ty, 'LORA_TCXO_V', left=True)
    cv.wire(cv.end('R305', '+3V3_LORA'), pt(vx, R))
    cv.flag(pt(vx + 1.5, ty))
    # NSS pull-up
    ny = cy + 8
    cv.wire(('U301', 19), pt(cx - 20, ny))
    rise(cv, 'R302', cx - 17, ny, 'LORA_NSS', left=True)
    lab(cv, 'LORA_NSS', cx - 20, ny, 'left')
    # DC-DC (routed up and over so the PA supply parts have room)
    cv.wire(('U301', 7), pt(cx + 9, cy - 6), pt(cx + 9, cy - 14), pt(cx + 23, cy - 14))
    cv.wire(('U301', 9), pt(cx + 11, cy - 5), pt(cx + 11, cy - 11), pt(cx + 14, cy - 11))
    cv.two('L301', (cx + 14) * u, (cy - 11) * u, 'h', first='LORA_DCC')
    cv.wire(pt(cx + 17, cy - 11), pt(cx + 19, cy - 11), pt(cx + 19, cy - 14))
    hang(cv, 'C304', cx + 23, cy - 14)
    # PA supply and TX filter, drawn as the Semtech application schematic
    yv = cy - 3                      # VR_PA row (pin 24)
    n1 = cx + 35                     # node where L1, L2 and C3 meet
    cv.wire(('U301', 24), pt(cx + 29, yv))
    cv.wire(pt(cx + 13, yv), pt(cx + 13, yv - 3), pt(cx + 15, yv - 3))
    e = ser(cv, 'C307', cx + 15, yv - 3, 'LORA_VR_PA'); cv.placed['C307'].above = True
    cv.wire(pt(*e), pt(e[0] + 1, yv - 3)); cv.power('GND', pt(e[0] + 1, yv - 3), 'right')
    cv.wire(pt(cx + 24, yv), pt(cx + 24, yv - 3), pt(cx + 26, yv - 3))
    e = ser(cv, 'C319', cx + 26, yv - 3, 'LORA_VR_PA'); cv.placed['C319'].above = True
    cv.wire(pt(*e), pt(e[0] + 1, yv - 3)); cv.power('GND', pt(e[0] + 1, yv - 3), 'right')
    e = ser(cv, 'L302', cx + 29, yv, 'LORA_VR_PA'); cv.placed['L302'].above = True
    cv.wire(pt(*e), pt(n1, yv), pt(n1, cy))
    e = ser(cv, 'L303', cx + 27, cy, 'LORA_RFO')
    cv.wire(('U301', 23), pt(cx + 27, cy))
    xn = n1 + 4                      # notch start
    cv.wire(pt(*e), pt(xn + 2, cy))
    hang(cv, 'C308', n1 + 2, cy)
    e = ser(cv, 'L304', xn + 2, cy, 'LTX1')
    cv.wire(pt(xn, cy), pt(xn, cy - 4), pt(xn + 2, cy - 4))
    e4 = ser(cv, 'C320', xn + 2, cy - 4, 'LTX1'); cv.placed['C320'].above = True
    n2 = e[0] + 2
    cv.wire(pt(*e4), pt(n2, cy - 4), pt(n2, cy)); cv.wire(pt(*e), pt(n2 + 5, cy))
    hang(cv, 'C309', n2 + 2, cy)
    e = ser(cv, 'C311', n2 + 5, cy, 'LTX2')
    e2 = ser(cv, 'L305', e[0] + 2, cy, 'LTX3'); cv.wire(pt(*e), pt(e[0] + 2, cy))
    x7 = e2[0] + 2
    hang(cv, 'C310', x7, cy, left=True)
    sx = x7 + 9                    # switch centre
    cv.place('U302', sx * u, (cy + 2) * u, mirror=True, ref_at=((sx - 3.5) * u, (cy - 2.2) * u), val_at=((sx - 3.5) * u, (cy + 5.6) * u))
    cv.wire(pt(*e2), ('U302', 1))
    # RX balun: C11 in series from the switch to RFI_P, L6 across the pins, C12 from RFI_N to ground
    ry = cy + 15
    cv.wire(('U301', 21), pt(cx + 18, cy + 2), pt(cx + 18, ry), pt(cx + 27, ry))
    cv.wire(('U301', 22), pt(cx + 23, cy + 1), pt(cx + 23, cy + 6))
    cv.two('L308', (cx + 19) * u, (cy + 6) * u, 'h', first='LORA_RFI_P').above = True
    cv.wire(pt(cx + 18, cy + 6), pt(cx + 19, cy + 6)); cv.wire(pt(cx + 22, cy + 6), pt(cx + 23, cy + 6))
    hang(cv, 'C313', cx + 23, cy + 6)
    e2 = ser(cv, 'C312', cx + 27, ry, 'LORA_RFI_P')
    hang(cv, 'C321', e2[0] + 3, ry)
    cv.wire(pt(*e2), pt(sx - 7, ry), pt(sx - 7, cy + 1), ('U302', 3))
    # antenna side
    e = ser(cv, 'C316', sx + 7, cy, 'LORA_SW_ANT')
    cv.wire(('U302', 5), pt(sx + 7, cy))
    x = e[0] + 2
    hang(cv, 'C317', x, cy)
    e2 = ser(cv, 'L309', x + 4, cy, 'LANT1')
    cv.wire(pt(*e), pt(x + 4, cy))
    x = e2[0] + 2
    hang(cv, 'C318', x, cy)
    jx = x + 6
    cv.place('J301', jx * u, cy * u, ref_at=((jx - 1) * u, (cy - 2.5) * u), val_at=((jx + 1.5) * u, (cy + 0.5) * u))
    cv.wire(pt(*e2), ('J301', 1))
    # switch control and supply
    cv.wire(('U302', 4), pt(sx + 7, cy + 2), pt(sx + 7, cy + 9), pt(sx + 12, cy + 9))
    hang(cv, 'C314', sx + 7, cy + 9)
    e = ser(cv, 'R303', sx + 12, cy + 9, 'LORA_SW_CTRL')
    cv.wire(pt(*e), pt(e[0] + 1, cy + 9)); lab(cv, 'LORA_TXEN', e[0] + 1, cy + 9)
    cv.wire(('U302', 6), pt(sx + 5, cy + 3), pt(sx + 5, cy + 17), pt(sx + 12, cy + 17))
    hang(cv, 'C315', sx + 5, cy + 17)
    e = ser(cv, 'R304', sx + 12, cy + 17, 'LORA_SW_VDD')
    cv.wire(pt(*e), pt(e[0] + 1, cy + 17)); lab(cv, '+3V3_LORA', e[0] + 1, cy + 17)
    cv.flag(pt(sx + 9, cy + 17))


    cv.box('Notes',
           '3.3 V TCXO, always on, fed from the LoRa rail through R305/C305. Output to XTA through 220 ohm and 10 pF. XTB open. Firmware: do not enable DIO3 TCXO control.\n'
           'RF circuit copied part for part from the Semtech SX1262 application schematic (reference design PCB_E428V03A). Values are from the Semtech SX1262MB1CAS 915 MHz parts list (BOM V1a).\n'
           'Semtech fits 0402 RF parts. These are 0603 so they can be changed by hand: confirm the match and harmonics on the VNA. DIO2 (LORA_TXEN) is high during transmit and selects RF1.', w=270)
lora.tree = ('col', [0, ('row', [1, 'TB'])])


# ============================================================== Network
def network(cv):
    # ---- USB
    x, y = 18, 26
    cv.box('USB-C (device)', 'VBUS does not power the board. D+/D- routed as a 90 ohm pair.')
    cv.place('J401', x * u, y * u)
    cv.wire(('J401', 'A4'), pt(x + 23, y - 6))
    cv.wire(pt(x + 9, y - 6), pt(x + 9, y - 7)); cv.power('VBUS', pt(x + 9, y - 7))
    cv.flag(pt(x + 13, y - 6))
    hang(cv, 'C402', x + 17, y - 6, 'VBUS')
    tp(cv, 'TP401', x + 23, y - 6)
    e = ser(cv, 'R401', x + 8, y - 4, 'USB_CC1'); cv.wire(('J401', 'A5'), pt(x + 8, y - 4))
    e2 = ser(cv, 'R402', x + 8, y - 3, 'USB_CC2'); cv.wire(('J401', 'B5'), pt(x + 8, y - 3))
    cv.placed['R401'].ref_at = ((x + 8.3) * u, (y - 5) * u); cv.placed['R401'].val_at = ((x + 10.4) * u, (y - 5) * u)
    cv.placed['R402'].ref_at = ((x + 8.3) * u, (y - 2) * u); cv.placed['R402'].val_at = ((x + 10.4) * u, (y - 2) * u)
    cv.wire(pt(*e), pt(x + 12, y - 4), pt(x + 12, y - 3)); cv.wire(pt(*e2), pt(x + 12, y - 3))
    cv.wire(pt(x + 12, y - 3), pt(x + 13, y - 3)); cv.power('GND', pt(x + 13, y - 3), 'right')
    ux = x + 28
    cv.place('U401', ux * u, (y + 1) * u, ref_at=((ux + 1) * u, (y - 1.5) * u), val_at=((ux + 1) * u, (y + 4.6) * u))
    cv.wire(('J401', 'A6'), ('U401', 1))                                  # D+
    cv.wire(('J401', 'B6'), pt(x + 8, y + 2), pt(x + 8, y + 1))
    cv.wire(('J401', 'A7'), pt(x + 10, y - 1), pt(x + 10, y))             # D-
    cv.wire(('J401', 'B7'), pt(x + 16, y), pt(x + 16, y + 2), ('U401', 3))
    sh = cv.P('J401', 'S1')
    cv.wire(sh, (sh[0], (y + 11) * u), pt(x - 8, y + 11))
    hang(cv, 'R403', x - 3, y + 11, 'USB_SHIELD'); hang(cv, 'C401', x - 8, y + 11, 'USB_SHIELD', left=True)

    # ---- W5500
    cx, cy = 74, 78
    cv.box('Ethernet: W5500, line network, RJ45 with magnetics')
    cv.place('U402', cx * u, cy * u)
    # digital supply
    cv.wire(('U402', 28), pt(cx - 1, cy - 18)); cv.power('+3V3', pt(cx - 1, cy - 18))
    cv.wire(pt(cx - 1, cy - 16), pt(cx - 7, cy - 16))
    hang(cv, 'C409', cx - 7, cy - 16, '+3V3', left=True)
    # analog supply rail
    A = cy - 33
    cv.wire(('U402', 4), pt(cx + 1, A), pt(cx + 51, A))
    xx = cx + 5
    for c in ['C403', 'C404', 'C405', 'C406', 'C407', 'C408']:
        hang(cv, c, xx, A); xx += 5
    e = ser(cv, 'FB401', cx + 51, A, 'ETH_AVDD')
    cv.wire(pt(*e), pt(e[0] + 3, A), pt(e[0] + 3, A - 1)); cv.power('+3V3', pt(e[0] + 3, A - 1))
    cv.flag(pt(cx + 3, A))
    # PMODE pull-ups
    for i, (pin, r) in enumerate(((45, 'R407'), (44, 'R406'), (43, 'R405'))):
        xr = cx - 17 - 5 * i
        yy = cy - 3 + i
        cv.wire(('U402', pin), pt(xr, yy))
        rise(cv, r, xr, yy, cv.parts['U402'].nets[str(pin)], left=True)
    # crystal
    xa, xb = cx - 26, cx - 11
    cv.wire(('U402', 30), pt(xa, cy + 1), pt(xa, cy + 14))
    cv.wire(('U402', 31), pt(xb, cy + 2), pt(xb, cy + 14))
    ym = cy + 7
    xm = (xa + xb) / 2
    cv.place('Y401', xm * u, ym * u, ref_at=((xm + 2) * u, (ym - 2.6) * u), val_at=((xm + 2) * u, (ym + 2.6) * u))
    cv.wire(pt(xa, ym), ('Y401', 1)); cv.wire(('Y401', 3), pt(xb, ym))
    e = ser(cv, 'R410', xm - 1.5, cy + 14, 'ETH_XI')
    cv.wire(pt(xa, cy + 14), pt(xm - 1.5, cy + 14)); cv.wire(pt(*e), pt(xb, cy + 14))
    hang(cv, 'C412', xa, cy + 14, left=True); hang(cv, 'C413', xb, cy + 14)
    # reserved pins to ground
    for pin in (38, 39, 40, 41, 42, 23):
        cv.wire(('U402', pin), (pt(cx - 8, 0)[0], cv.P('U402', pin)[1]))
    cv.wire(pt(cx - 8, cy + 4), pt(cx - 8, cy + 11)); cv.power('GND', pt(cx - 8, cy + 11))
    # bias, caps
    e = ser(cv, 'R404', cx + 8, cy + 7, 'ETH_EXRES'); cv.wire(('U402', 10), pt(cx + 8, cy + 7))
    cv.wire(('U402', 20), pt(cx + 19, cy + 9)); hang(cv, 'C410', cx + 19, cy + 9)
    cv.wire(('U402', 22), pt(cx + 12, cy + 10)); hang(cv, 'C411', cx + 12, cy + 10)
    # TX pair and centre tap. Rows are five squares apart so each resistor has a square of wire at both ends.
    yP, yT, yN = cy - 25, cy - 20, cy - 15       # TXP row, TCT row, TXN row
    rP, rN = cy - 12, cy + 1                      # RX rows
    JX = cx + 57                                # jack pin column
    jy = yP + 3                                 # jack centre row: TD+ jy-3, TCT jy-2, TD- jy-1, RD+ jy, RCT jy+1, RD- jy+2
    cv.place('J403', (JX + 8) * u, jy * u)
    xb_, xc_, xe_, xd_ = JX - 9, JX - 7, JX - 5, JX - 3
    cv.wire(('U402', 2), pt(cx + 8, cy - 9), pt(cx + 8, yP), ('J403', 1))
    cv.wire(('U402', 1), pt(cx + 10, cy - 10), pt(cx + 10, yN))
    cv.wire(pt(cx + 10, yN), pt(xb_, yN), pt(xb_, jy - 1), ('J403', 2))
    # TX: 49.9 ohm from each line up to the analog rail, centre tap fed through R413 with C414 to ground
    xn, xt, xr = cx + 35, cx + 40, cx + 45
    cv.wire(pt(xn, A), pt(xn, yP - 6)); hang(cv, 'R412', xn, yP - 6, 'ETH_AVDD'); cv.wire(pt(xn, yP - 1), pt(xn, yN))
    rise(cv, 'R411', xt, yP, 'ETH_TXP'); cv.wire(pt(xt, yP - 5), pt(xt, A))
    hang(cv, 'R413', xr, A, 'ETH_AVDD')
    cv.wire(pt(xr, A + 5), pt(xr, yT), pt(xr - 3, yT)); cv.wire(('J403', 4), pt(xr, jy - 2))
    e = ser(cv, 'C414', xr - 3, yT, 'ETH_TCT', -1); cv.placed['C414'].above = True
    cv.wire(pt(*e), pt(e[0] - 1, yT), pt(e[0] - 1, yT + 1)); cv.power('GND', pt(e[0] - 1, yT + 1))
    # RX: 82 ohm from each pin to the RX centre tap node, 6.8 nF in series to the jack
    cv.wire(('U402', 6), pt(cx + 12, cy - 6), pt(cx + 12, rP), pt(cx + 30, rP))
    cv.wire(('U402', 5), pt(cx + 14, cy - 7), pt(cx + 14, rN), pt(cx + 30, rN))
    xq = cx + 24
    cv.two('R414', xq * u, rP * u, 'v', first='ETH_RXP'); hang(cv, 'R415', xq, rP + 8, 'ETH_RCT')
    cv.wire(pt(xq, rP + 5), pt(xq, rP + 8))
    e1 = ser(cv, 'C415', cx + 30, rP, 'ETH_RXP'); e2 = ser(cv, 'C416', cx + 30, rN, 'ETH_RXN')
    cv.placed['C416'].above = True
    cv.wire(pt(xq, rP + 6), pt(xe_, rP + 6), pt(xe_, jy + 1), ('J403', 5))
    cv.wire(pt(xq, rP + 7), pt(xq - 2, rP + 7)); e = ser(cv, 'C417', xq - 2, rP + 7, 'ETH_RCT', -1)
    cv.wire(pt(*e), pt(e[0] - 1, rP + 7), pt(e[0] - 1, rP + 8)); cv.power('GND', pt(e[0] - 1, rP + 8))
    cv.wire(pt(*e1), pt(xc_, rP), pt(xc_, jy), ('J403', 3))
    cv.wire(pt(*e2), pt(xd_, rN), pt(xd_, jy + 2), ('J403', 6))
    # chassis
    c8, csh = cv.P('J403', 8), cv.P('J403', 'SH')
    yc = jy + 6
    cv.wire(c8, (c8[0], yc * u)); cv.wire(csh, (csh[0], yc * u)); cv.wire((c8[0], yc * u), pt(csh[0] / u + 8, yc))
    hang(cv, 'R419', c8[0] / u, yc, 'ETH_CHASSIS', left=True); hang(cv, 'C419', csh[0] / u + 4, yc, 'ETH_CHASSIS')
    cv.flag(pt(csh[0] / u + 8, yc))
    # LEDs
    RX_ = JX + 17
    e = ser(cv, 'R417', RX_ + 1, jy + 1, 'ETH_LEDG_A'); cv.wire(('J403', 9), pt(RX_ + 1, jy + 1))
    e = ser(cv, 'R418', RX_ + 1, jy - 3, 'ETH_LEDY_A'); cv.wire(('J403', 12), pt(RX_ + 1, jy - 3))
    cv.wire(('U402', 25), pt(RX_ + 12, cy + 3), pt(RX_ + 12, jy + 2), ('J403', 10))
    cv.wire(('U402', 27), pt(RX_ + 14, cy + 5), pt(RX_ + 14, jy - 2), ('J403', 11))

    # ---- pull-ups, microSD
    cv.box('Chip-select and interrupt pull-ups')
    for i, r in enumerate(['R408', 'R409', 'R422']):
        pullups(cv, 12, 54 + i * 12, [r])
    cv.box('microSD (SPI mode)')
    sx, sy = 96, 27
    cv.place('J402', sx * u, sy * u)
    cv.wire(('J402', 1), pt(sx - 12, sy - 4)); rise(cv, 'R420', sx - 12, sy - 4, 'SD_DAT2', left=True)
    cv.wire(('J402', 8), pt(sx - 24, sy + 3)); rise(cv, 'R421', sx - 24, sy + 3, 'SD_DAT1', left=True)
    shunts(cv, ['C420', 'C421'], 120, 26, '+3V3', 6)
    cv.wire(pt(118, 26), cv.end('C421', '+3V3')); cv.wire(pt(118, 26), pt(118, 25)); cv.power('+3V3', pt(118, 25))


    cv.box('Ethernet notes',
           'PMODE all high = auto-negotiation. Reset tied to the system EN net. TX and RX pairs routed as 100 ohm differential.\n'
           'Line network values and wiring are from the WIZnet W5500 reference schematic (external magnetics, v1.1).\n'
           'CHECK J403 LED pin order (9/10 green, 11/12 yellow) against the HR911105A datasheet.', w=100)
network.tree = ('col', [('row', [1, 2]), ('row', [0, ('col', [3, ('row', [4, 'TB'])])])])


# ============================================================== Buses
def buses(cv):
    # ---- CAN
    cx, cy = 26, 26
    cv.box('CAN (SN65HVD230), Robust IO J4 pinout',
           'Pin 1 CANH, 2 CANL, 3 +V, 4 GND. +V passes between J501 and J502; JP502 joins it to this board 5 V rail only if wanted.')
    cv.place('U501', cx * u, cy * u)
    ty = cv.P('U501', 3)[1] / u
    cv.wire(('U501', 3), pt(cx, ty - 4)); cv.power('+3V3', pt(cx, ty - 4))
    cv.wire(pt(cx, ty - 2), pt(cx - 15, ty - 2)); hang(cv, 'C501', cx - 15, ty - 2, '+3V3', left=True)
    cv.wire(('U501', 8), pt(cx - 8, cy + 2)); hang(cv, 'R501', cx - 8, cy + 2, left=True)
    yH, yL = cy - 2, cy + 8
    jx = cx + 48
    cv.place('J501', jx * u, (cy - 1) * u)
    cv.place('J502', jx * u, (cy + 12) * u)
    jp = cv.P('J501', 1)[0] / u
    assert cv.P('J501', 1)[1] / u == yH
    xL, xH, xV = jp - 8, jp - 6, jp - 4            # trunks that carry CANL, CANH and +V down to J502
    cv.wire(('U501', 7), pt(cx + 8, cy), pt(cx + 8, yH), ('J501', 1))
    cv.wire(('U501', 6), pt(cx + 10, cy + 1), pt(cx + 10, yL), pt(xL, yL))
    cv.wire(pt(xH, yH), pt(xH, cy + 11), ('J502', 1))
    cv.wire(('J501', 2), pt(xL, cy - 1), pt(xL, cy + 12), ('J502', 2))
    cv.wire(('J501', 3), pt(xV, cy), pt(xV, cy + 13), ('J502', 3))
    e = ser(cv, 'JP502', xV + 2, cy + 5, 'CAN_VBUS'); cv.wire(pt(xV, cy + 5), pt(xV + 2, cy + 5))
    # TVS below
    dx = cx + 16
    cv.place('D501', dx * u, (yL + 5) * u, ref_at=((dx + 2.6) * u, (yL + 4.4) * u))
    cv.wire(('D501', 2), pt(dx + 1, yL)); cv.wire(('D501', 1), pt(dx - 1, yH))
    # termination
    stack(cv, ['R502', 'JP501'], cx + 24, yH, 'CANH')

    # ---- RS-485
    cx, cy = 34, 80
    cv.box('RS-485 / RS-422, isolated (ADM2587E)')
    cv.place('U502', cx * u, cy * u, ref_at=((cx - 7) * u, (cy - 8.3) * u), val_at=((cx - 8) * u, (cy + 8.1) * u))
    # logic supply
    R = cy - 12
    cv.wire(('U502', 8), pt(cx - 8, cy - 6), pt(cx - 8, R - 1)); cv.wire(('U502', 2), pt(cx - 8, cy - 5), pt(cx - 8, cy - 6))
    xx = cx - 11
    for c in ['C502', 'C503', 'C505', 'C504']:
        hang(cv, c, xx, R, '+3V3', left=True); xx -= 5
    cv.wire(pt(cx - 8, R), pt(xx + 5, R)); cv.power('+3V3', pt(cx - 8, R - 1))
    # DE pull-down, grounds
    cv.wire(('U502', 6), pt(cx - 22, cy - 1)); lab(cv, 'RS485_DE', cx - 22, cy - 1, 'left')
    hang(cv, 'R503', cx - 19, cy - 1, 'RS485_DE', left=True)
    for pin in (1, 3, 9, 10):
        cv.wire(('U502', pin), (pt(cx - 8, 0)[0], cv.P('U502', pin)[1]))
    cv.wire(pt(cx - 8, cy + 2), pt(cx - 8, cy + 6)); cv.power('GND', pt(cx - 8, cy + 6))
    # isolated supply
    V = cy - 21
    cv.wire(('U502', 12), pt(cx + 7, cy - 6), pt(cx + 7, V)); cv.wire(('U502', 19), pt(cx + 7, cy - 5), pt(cx + 7, cy - 6))
    xx = cx + 11
    for c in ['C507', 'C509', 'C508', 'C506']:
        hang(cv, c, xx, V, 'VISO'); xx += 5
    stack(cv, ['R509', 'D504'], cx + 1, V, 'VISO')
    cv.wire(pt(cx + 1, V), pt(cx + 7, V)); cv.wire(pt(cx + 7, V), pt(xx - 5, V))
    cv.wire(pt(cx + 1, V), pt(cx + 1, V - 1)); cv.power('VISO', pt(cx + 1, V - 1))
    for pin in (11, 14, 16, 20):
        cv.wire(('U502', pin), (pt(cx + 8, 0)[0], cv.P('U502', pin)[1]))
    cv.wire(pt(cx + 8, cy + 2), pt(cx + 8, cy + 7)); cv.power('ISO_GND', pt(cx + 8, cy + 7))
    cv.wire(pt(cx + 8, cy + 6), pt(cx + 10, cy + 6)); cv.flag(pt(cx + 10, cy + 6))
    # bus rows: ten squares between the rows of a pair so a resistor and a jumper fit in series with wire at each end
    rA, rB, rY, rZ = cy - 12, cy - 2, cy + 8, cy + 18
    JX = cx + 84
    jy = cy + 3     # J503 centre: A jy-2, B jy-1, Y jy, Z jy+1, ISO jy+2
    cv.place('J503', (JX + 2) * u, jy * u)
    cv.wire(('U502', 18), pt(cx + 16, cy - 3), pt(cx + 16, rA), pt(JX - 3, rA), pt(JX - 3, jy - 2), ('J503', 1))
    cv.wire(('U502', 17), pt(JX - 5, rB), pt(JX - 5, jy - 1), ('J503', 2))
    cv.wire(('U502', 13), pt(cx + 14, cy - 1), pt(cx + 14, rY), pt(JX - 9, rY), pt(JX - 9, jy), ('J503', 3))
    cv.wire(('U502', 15), pt(cx + 12, cy), pt(cx + 12, rZ), pt(JX - 7, rZ), pt(JX - 7, jy + 1), ('J503', 4))
    cv.wire(('J503', 5), pt(JX - 1, jy + 2), pt(JX - 1, jy + 4)); cv.power('ISO_GND', pt(JX - 1, jy + 4))
    # bias: jumper off the line, then the resistor sideways to the rail
    xbz = cx + 32
    rise(cv, 'JP507', xbz, rA, 'RS485_A', left=True)
    cv.wire(pt(xbz, rA - 5), pt(xbz + 2, rA - 5)); ser(cv, 'R506', xbz + 2, rA - 5, 'RS485_BP')
    hang(cv, 'JP508', xbz, rB, 'RS485_B')
    cv.wire(pt(xbz, rB + 5), pt(xbz + 2, rB + 5)); ser(cv, 'R507', xbz + 2, rB + 5, 'RS485_BN')
    # terminations
    xt = cx + 46
    stack(cv, ['R504', 'JP505'], xt, rA, 'RS485_A')
    stack(cv, ['R505', 'JP506'], xt, rY, 'RS485_Y')
    # 2-wire jumpers
    x1, x2 = cx + 54, cx + 63
    rise(cv, 'JP503', x1, rY, 'RS485_Y'); cv.wire(pt(x1, rY - 5), pt(x1, rA))
    hang(cv, 'JP504', x2, rB, 'RS485_B'); cv.wire(pt(x2, rB + 5), pt(x2, rZ))
    # TVS
    xd = cx + 72
    cv.place('D502', xd * u, (rA + 5) * u, 270, ref_at=((xd + 1.2) * u, (rA + 3.9) * u))
    cv.place('D503', xd * u, (rY + 5) * u, 270, ref_at=((xd + 1.2) * u, (rY + 3.9) * u))
    for d, (ra, rb) in (('D502', (rA, rB)), ('D503', (rY, rZ))):
        ends = sorted([cv.P(d, 1), cv.P(d, 2)], key=lambda p: p[1])
        cv.wire(pt(xd, ra), ends[0]); cv.wire(ends[1], pt(xd, rb))

    # ---- RS-232
    cx, cy = 130, 30
    cv.box('RS-232 (MAX3232E)', 'RS232_TX/RX are GPIO43/44 (UART0). The boot ROM prints on this port at reset.\nR508 lets a bring-up UART on the pogo pad override the transceiver.')
    cv.place('U503', cx * u, cy * u)
    # flying capacitors: jogged out so each has a square of wire at both ends
    cv.wire(('U503', 1), pt(cx - 11, cy - 9), pt(cx - 11, cy - 11), pt(cx - 14, cy - 11))
    cv.two('C510', (cx - 14) * u, (cy - 11) * u, 'v', first='RS232_C1P', left=True)
    cv.wire(('U503', 3), pt(cx - 14, cy - 6))
    cv.wire(('U503', 4), pt(cx + 11, cy - 9), pt(cx + 11, cy - 11), pt(cx + 14, cy - 11))
    cv.two('C511', (cx + 14) * u, (cy - 11) * u, 'v', first='RS232_C2P')
    cv.wire(('U503', 5), pt(cx + 14, cy - 6))
    cv.wire(('U503', 2), pt(cx + 25, cy - 4)); hang(cv, 'C512', cx + 25, cy - 4, 'RS232_VP')
    cv.wire(('U503', 6), pt(cx + 18, cy - 1)); hang(cv, 'C513', cx + 18, cy - 1, 'RS232_VN')
    ty = cv.P('U503', 16)[1] / u
    cv.wire(('U503', 16), pt(cx, ty - 3)); cv.power('+3V3', pt(cx, ty - 3))
    cv.wire(pt(cx, ty - 1), pt(cx + 20, ty - 1)); hang(cv, 'C514', cx + 20, ty - 1, '+3V3')
    e = ser(cv, 'R508', cx - 10, cy + 5, 'RS232_RX_T', -1); cv.wire(('U503', 12), pt(cx - 10, cy + 5))
    jx = cx + 28
    cv.place('J504', jx * u, (cy + 11) * u)
    cv.wire(('U503', 14), pt(cx + 11, cy + 1), pt(cx + 11, cy + 10), ('J504', 1))
    cv.wire(('U503', 13), pt(cx + 9, cy + 5), pt(cx + 9, cy + 11), ('J504', 2))

    # ---- probe points
    cv.box('Probe points')
    for i, r in enumerate(['TP501', 'TP502', 'TP503', 'TP504', 'TP505', 'TP506']):
        testpoints(cv, 126, 60 + i * 6, [r])


    cv.box('RS-485 notes',
           'Default is 2-wire RS-485 (JP503, JP504 bridged). Cut both for RS-422 / 4-wire. Receiver always enabled. No copper under U502 on any layer.\n'
           'Decoupling per the ADM2587E datasheet. CHECK placement rules in ADI AN-0971 (isolated supply emissions).', w=270)
buses.tree = ('col', [('row', [0, 2]), ('row', [1, 3]), ('row', [4, 'TB'])])


# ============================================================== Expansion
def expansion(cv):
    cv.box('Expansion SPI: series resistors and chip-select pull-ups',
           'EXP_* come from the MCU. *_R go to the mikroBUS socket and the EXP header.')
    for i, (r, a) in enumerate((('R601', 'EXP_SCK'), ('R602', 'EXP_MOSI'), ('R603', 'EXP_MISO'))):
        y = 22 + i * 5
        e = ser(cv, r, 22, y, a)
        cv.wire(pt(19, y), pt(22, y)); lab(cv, a, 19, y, 'left')
        cv.wire(pt(*e), pt(e[0] + 3, y)); lab(cv, a + '_R', e[0] + 3, y)
    pullups(cv, 12, 39, ['R604', 'R605'])

    cv.box('mikroBUS socket', 'Rows 22.86 mm apart per the mikroBUS standard. Left row J601, right row J602.')
    cv.place('J601', 82 * u, 28 * u, ref_at=(80 * u, 23 * u), val_at=(76 * u, 34 * u))
    cv.place('J602', 92 * u, 28 * u, mirror=True, ref_at=(88 * u, 23 * u), val_at=(84 * u, 34 * u))
    shunts(cv, ['C601'], 60, 44, '+3V3'); cv.power('+3V3', pt(60, 44))
    shunts(cv, ['C602'], 70, 44, '+5V'); cv.power('+5V', pt(70, 44))

    cv.box('Qwiic (I2C) and expansion header')
    cv.place('J603', 134 * u, 22 * u)
    cv.place('J604', 142 * u, 38 * u)

    cv.box('Bus activity LEDs (buffered from the 3.3 V logic lines)',
           'The lines idle high. Each LED lights while its line is low, so brightness follows traffic. RS-232 is UART0: its LEDs also show the boot messages.')
    for n in (1, 2, 3):
        ux, uy = 30 + (n - 1) * 48, 130
        U, Cc = f'U60{n}', f'C60{n + 2}'
        cv.place(U, ux * u, uy * u)
        for pin in (1, 3):
            p = cv.P(U, pin); x, y = p[0] / u, p[1] / u
            cv.wire(p, pt(x - 2, y)); lab(cv, cv.parts[U].nets[str(pin)], x - 2, y, 'left')
        for pin, r, d in ((6, f'R6{4 + 2 * n:02d}', f'D6{2 * n - 1:02d}'), (4, f'R6{5 + 2 * n:02d}', f'D6{2 * n:02d}')):
            p = cv.P(U, pin); x, y = p[0] / u, p[1] / u
            net = cv.parts[U].nets[str(pin)]
            cv.wire(p, pt(x + 2, y))
            e = ser(cv, r, x + 2, y, net)
            cv.wire(pt(*e), pt(e[0] + 4, y))
            e = ser(cv, d, e[0] + 4, y, net + '_A')
            cv.wire(pt(*e), pt(e[0] + 3, y), pt(e[0] + 3, y + 1)); cv.power('GND', pt(e[0] + 3, y + 1))
        p = cv.P(U, 5); x, y = p[0] / u, p[1] / u
        cv.wire(p, pt(x - 10, y)); cv.wire(pt(x - 2, y), pt(x - 2, y - 1)); cv.power('+3V3', pt(x - 2, y - 1))
        e = ser(cv, Cc, x - 10, y, '+3V3', -1); cv.placed[Cc].above = True
        cv.wire(pt(*e), pt(e[0] - 1, y), pt(e[0] - 1, y + 1)); cv.power('GND', pt(e[0] - 1, y + 1))
        p = cv.P(U, 2); x, y = p[0] / u, p[1] / u
        cv.wire(p, pt(x + 2, y), pt(x + 2, y + 1)); cv.power('GND', pt(x + 2, y + 1))

    cv.box('Bottom-side pogo pads (bring-up fixture)')
    testpoints(cv, 10, 64, ['TP611', 'TP612', 'TP613', 'TP614', 'TP615'])
    testpoints(cv, 10, 76, ['TP616', 'TP617', 'TP618', 'TP619', 'TP620'])
    cv.box('Probe points')
    testpoints(cv, 10, 90, ['TP601', 'TP602'])
expansion.tree = ('col', [('row', [0, 1, 2]), 3, ('row', [4, ('col', [5, 'TB'])])])


# ============================================================== Coupon
def coupon(cv):
    cv.box('Breakaway impedance test coupon: through lines, SMA edge launch at each end')
    for i in range(6):
        a, b = f'J7{2*i+1:02d}', f'J7{2*i+2:02d}'
        col, row = i % 2, i // 2
        x, y = 16 + col * 46, 24 + row * 15
        cv.place(a, x * u, y * u, mirror=True, ref_at=((x - 2) * u, (y - 2.5) * u), val_at=((x + 5) * u, (y - 1) * u))
        cv.place(b, (x + 28) * u, y * u, ref_at=((x + 27) * u, (y - 2.5) * u), val_at=((x + 5) * u, (y + 1.6) * u))
        cv.placed[b].hide_value = True
        cv.wire((a, 1), (b, 1))
    cv.box('Notes', 'Geometry in docs/stackup.md. Fit SMA connectors only on the lines being measured.\nExcluded from the main board: the coupon is its own board in hardware/coupon.', w=150)
coupon.paper = 'A4'
coupon.tree = ('col', [0, ('row', [1, 'TB'])])
