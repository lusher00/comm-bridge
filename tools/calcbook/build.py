#!/usr/bin/env python3
"""Builds the comm-bridge design calculation book.

    python3 tools/calcbook/build.py            -> docs/design-calcs.html
    then print that file to PDF (see README.md in this folder)

Numbers come from calcs.py. Nothing on the sheets is typed in by hand
except datasheet constants, which are named where they are used."""
import base64, math, os, sys
from calcs import V, P, B, T, LED, D, U, R

HERE = os.path.dirname(os.path.abspath(__file__))
DATE = '19 DEC 2026'
PROJECT = 'COMM-BRIDGE  REV A'
BY = 'R. LUSH'

def f(x, d=2): return f'{x:.{d}f}'
def fr(a, b): return f'<span class="fr"><span>{a}</span><span>{b}</span></span>'
def box(x): return f'<span class="res">{x}</span>'
CHK = '<svg class="ck" viewBox="0 0 16 14"><path d="M1.5 8 L5.5 12.5 L14.5 1.5"/></svg>'
def ok(x='OK'): return f'<span class="ok">{CHK}{x}</span>'
def flag(x): return f'<p class="flag"><b>OPEN</b> {x}</p>'
import re
_KEEP = re.compile(r'(<sub>.*?</sub>|<[^>]+>|&[a-z]+;|(?<=\d )(?:mm|mA|mV|mW|mΩ|kΩ|nF|pF|µF|µH|nH|kHz|MHz|GHz|kbit/s|kV|dBm|dB|ms|ns|ps|µs|k|m|oz)(?![A-Za-z])|\w(?=<sub>)|[α-ωµ]|\beFuse\b|\(mA\)|\bs(?= =)|\btan\b)')
def up(x):
    parts = _KEEP.split(x)
    return ''.join(p if i % 2 else p.upper() for i, p in enumerate(parts))
def h(x): return f'<h3>{up(x)}</h3>'
def p(x): return f'<p>{x}</p>'
def e(x): return f'<p class="e">{x}</p>'
def nt(x): return f'<p class="n">{x}</p>'
def gap(): return '<p class="gap"></p>'
def tbl(head, rows, cls=''):
    o = f'<table class="{cls}"><tr>' + ''.join(f'<th>{up(str(c))}</th>' for c in head) + '</tr>'
    for r in rows: o += '<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>'
    return o + '</table>'
def cols(a, b, wa='50%'): return f'<div class="cols"><div style="width:{wa}">{a}</div><div style="flex:1">{b}</div></div>'

# ------------------------------------------------------------------ sketches
class Sk:
    def __init__(s, w, hh): s.w, s.h, s.shapes, s.text = w, hh, [], []
    def rect(s, x, y, w, hh, fill='none', dash=False):
        s.shapes.append(f'<rect x="{x}" y="{y}" width="{w}" height="{hh}" fill="{fill}"' + (' stroke-dasharray="5 4"' if dash else '') + '/>'); return s
    def line(s, *pts, dash=False, red=False):
        d = 'M' + ' L'.join(f'{x} {y}' for x, y in pts)
        s.shapes.append(f'<path d="{d}"' + (' stroke-dasharray="5 4"' if dash else '') + (' class="r"' if red else '') + '/>'); return s
    def arrow(s, x1, y1, x2, y2, red=False):
        import math
        a = math.atan2(y2 - y1, x2 - x1); L = 7
        p1 = (x2 - L * math.cos(a - .4), y2 - L * math.sin(a - .4)); p2 = (x2 - L * math.cos(a + .4), y2 - L * math.sin(a + .4))
        s.line((x1, y1), (x2, y2), red=red); s.line((round(p1[0], 1), round(p1[1], 1)), (x2, y2), (round(p2[0], 1), round(p2[1], 1)), red=red); return s
    def t(s, x, y, txt, size=12, anchor='middle', red=False, bold=False):
        s.text.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}"' + (' class="r"' if red else '') + (' font-weight="600"' if bold else '') + f'>{txt}</text>'); return s
    def blk(s, x, y, w, hh, l1, l2=None, size=12, fill='none'):
        s.rect(x, y, w, hh, fill)
        if l2: s.t(x + w / 2, y + hh / 2 - 2, l1, size, bold=True); s.t(x + w / 2, y + hh / 2 + 12, l2, size - 1.5)
        else: s.t(x + w / 2, y + hh / 2 + 4, l1, size, bold=True)
        return s
    def resv(s, x, y, L=44):
        z = [(x, y), (x, y + 8)] + [(x + (5 if i % 2 == 0 else -5), y + 8 + (L - 16) * (i + .5) / 6) for i in range(6)] + [(x, y + L - 8), (x, y + L)]
        return s.line(*[(round(a, 1), round(b, 1)) for a, b in z])
    def resh(s, x, y, L=44):
        z = [(x, y), (x + 8, y)] + [(x + 8 + (L - 16) * (i + .5) / 6, y + (5 if i % 2 == 0 else -5)) for i in range(6)] + [(x + L - 8, y), (x + L, y)]
        return s.line(*[(round(a, 1), round(b, 1)) for a, b in z])
    def indh(s, x, y, L=50):
        n = 4; r = (L - 12) / (2 * n)
        d = f'M{x} {y} L{x + 6} {y} ' + ' '.join(f'A{r} {r} 0 0 1 {round(x + 6 + 2 * r * (i + 1), 1)} {y}' for i in range(n)) + f' L{x + L} {y}'
        s.shapes.append(f'<path d="{d}"/>'); return s
    def gnd(s, x, y): return s.line((x - 9, y), (x + 9, y)).line((x - 6, y + 4), (x + 6, y + 4)).line((x - 3, y + 8), (x + 3, y + 8))
    def dot(s, x, y): s.shapes.append(f'<circle cx="{x}" cy="{y}" r="2.4" class="f"/>'); return s
    def html(s):
        return (f'<svg class="sk" viewBox="0 0 {s.w} {s.h}" width="{s.w}" height="{s.h}"><g filter="url(#wob)">' + ''.join(s.shapes)
                + '</g>' + ''.join(s.text) + '</svg>')

def sk_block():
    s = Sk(640, 400)
    s.blk(250, 150, 140, 90, 'ESP32-S3FN8', 'QFN56 · 8 MB flash', 13)
    # left: wired buses
    for i, (a, b, c) in enumerate([('SN65HVD230', 'CAN', 'J501, J502'), ('ADM2587E', 'RS-485/422 iso', 'J503'), ('MAX3232E', 'RS-232', 'J504')]):
        y = 104 + i * 72
        s.blk(110, y, 110, 40, a, b, 11); s.line((220, y + 20), (250, 165 + i * 30)); s.line((84, y + 20), (110, y + 20)); s.t(80, y + 24, c, 10.5, 'end')
    s.rect(102, 168, 126, 56, dash=True); s.t(165, 239, '2.5 kV barrier', 10, red=True)
    # right: network
    for i, (a, b, c) in enumerate([('W5500', 'Ethernet', 'RJ45'), ('SX1262', 'LoRa 915 MHz', 'SMA'), ('USB-C', 'device', ''), ('microSD', 'SPI', '')]):
        y = 96 + i * 54
        s.blk(430, y, 110, 40, a, b, 11); s.line((390, 160 + i * 23), (430, y + 20))
        if c: s.line((540, y + 20), (580, y + 20)); s.t(584, y + 24, c, 10.5, 'start')
    s.t(410, 150, 'SPI', 10); s.t(411, 222, 'USB', 10)
    # top: 2.4 GHz
    s.blk(250, 66, 60, 34, 'CLC', None, 11); s.blk(330, 66, 60, 34, 'CLC', None, 11)
    s.line((280, 150), (280, 100)); s.line((310, 83), (330, 83)); s.line((390, 83), (410, 83), (410, 40))
    s.line((398, 26), (410, 40), (422, 26)).line((410, 40), (410, 22)); s.t(432, 34, 'PCB IFA', 10.5, 'start')
    s.line((320, 83), (320, 46)); s.t(320, 40, 'U.FL test', 10.5)
    s.t(244, 80, '2.4 GHz', 10.5, 'end'); s.t(244, 94, '50 Ω L1', 10.5, 'end')
    # bottom: expansion
    s.blk(232, 280, 176, 34, 'mikroBUS · Qwiic · header', None, 11); s.line((320, 240), (320, 280)); s.t(366, 264, 'SPI · I2C · UART', 10)
    # power strip
    y = 346
    s.t(34, y + 22, '24 V', 12, bold=True); s.arrow(56, y + 18, 92, y + 18)
    for i, (a, b) in enumerate([('TPS26600', 'eFuse 1.5 A'), ('TPS54360B', '24 → 5 V'), ('TLV62569', '5 → 3.3 V')]):
        x = 94 + i * 170
        s.blk(x, y, 120, 36, a, b, 11)
        if i < 2: s.arrow(x + 120, y + 18, x + 168, y + 18)
    s.arrow(554, y + 18, 600, y + 18); s.t(604, y + 22, '3V3', 11, 'start', bold=True)
    s.t(410, y + 10, '+5V', 10.5); s.t(240, y + 10, '+24V', 10.5)
    return s.html()

def sk_power():
    s = Sk(650, 150)
    xs = [10, 130, 300, 470]
    s.t(34, 44, 'J101', 11); s.t(34, 60, '24 V', 12, bold=True); s.arrow(60, 52, 128, 52)
    s.t(94, 44, f'{f(P["iin24"])} A', 11, red=True)
    s.blk(130, 30, 120, 44, 'TPS26600', 'limit 1.49 A', 11); s.arrow(250, 52, 298, 52)
    s.blk(300, 30, 120, 44, 'TPS54360B', 'η ≈ 0.88', 11); s.arrow(420, 52, 468, 52)
    s.t(444, 44, f'{f(P["i5"])} A', 11, red=True)
    s.blk(470, 30, 120, 44, 'TLV62569', 'η ≈ 0.90', 11); s.arrow(590, 52, 640, 52)
    s.t(616, 44, f'{f(P["i33"])} A', 11, red=True)
    s.line((444, 52), (444, 110)); s.arrow(444, 110, 500, 110); s.t(506, 108, '+5V loads 0.52 A', 11, 'start'); s.t(506, 123, '(mikroBUS, status LED)', 10.5, 'start')
    s.dot(444, 52)
    s.line((190, 74), (190, 110)); s.t(190, 124, 'RTN island', 10.5); s.t(190, 138, '(not GND)', 10.5)
    s.t(274, 22, '+24V', 10.5); s.t(444, 22, '+5V', 10.5); s.t(616, 22, '+3V3', 10.5)
    return s.html()

def sk_stack():
    s = Sk(310, 250)
    x, w = 70, 150
    ys = [30, 42, 78, 86, 170, 178, 214, 226]
    s.rect(x, 30, w, 12, 'url(#hatch)'); s.rect(x, 78, w, 8, 'url(#hatch)'); s.rect(x, 170, w, 8, 'url(#hatch)'); s.rect(x, 214, w, 12, 'url(#hatch)')
    s.rect(x, 42, w, 36); s.rect(x, 86, w, 84); s.rect(x, 178, w, 36)
    for y, a in ((40, 'L1'), (86, 'L2'), (178, 'L3'), (224, 'L4')): s.t(62, y, a, 12, 'end', bold=True)
    s.t(234, 40, '1 oz  0.035', 10.5, 'start'); s.t(234, 64, '7628  0.2104', 10.5, 'start'); s.t(234, 86, '½ oz  0.0175', 10.5, 'start')
    s.t(234, 132, 'core  1.065', 10.5, 'start'); s.t(234, 178, '½ oz  0.0175', 10.5, 'start'); s.t(234, 200, '7628  0.2104', 10.5, 'start')
    s.t(234, 226, '1 oz  0.035', 10.5, 'start')
    s.t(145, 64, 'prepreg', 10.5); s.t(145, 132, 'FR-4 core', 10.5); s.t(145, 200, 'prepreg', 10.5)
    s.t(145, 244, 'all dimensions mm', 10)
    return s.html()

def sk_ustrip():
    s = Sk(310, 150)
    s.rect(20, 96, 270, 10, 'url(#hatch)'); s.rect(20, 40, 270, 56)
    s.rect(125, 28, 60, 12, 'url(#hatch)')
    s.line((125, 18), (125, 8)).line((185, 18), (185, 8)); s.arrow(140, 13, 126, 13); s.arrow(170, 13, 184, 13); s.t(155, 17, 'W', 12, bold=True)
    s.arrow(60, 60, 60, 41); s.arrow(60, 76, 60, 95); s.t(60, 72, 'h', 12, bold=True)
    s.line((190, 28), (214, 28)).line((190, 40), (214, 40)); s.t(220, 38, 't', 12, 'start', bold=True)
    s.t(240, 72, 'ε', 12); s.t(248, 76, 'r', 9); s.t(155, 124, 'L2 ground plane', 10.5); s.t(96, 24, 'L1', 10.5)
    s.t(155, 142, 'h = 0.2104   t = 0.035   mm', 10.5)
    return s.html()

def sk_bias():
    s = Sk(240, 300)
    x = 80
    s.line((x - 22, 16), (x + 22, 16)); s.t(x, 10, 'VISO  3.3 V', 11); s.line((x, 16), (x, 30)); s.resv(x, 30, 50); s.t(x - 14, 60, 'R506', 10.5, 'end'); s.t(x + 14, 60, '680', 11, 'start')
    s.line((x, 80), (x, 100)); s.dot(x, 100); s.line((x, 100), (170, 100)); s.t(176, 104, 'A', 12, 'start', bold=True)
    s.line((x, 100), (x, 120)); s.resv(x, 120, 50); s.t(x - 14, 150, 'R504', 10.5, 'end'); s.t(x + 14, 144, '120', 11, 'start'); s.t(x + 14, 158, '(JP505)', 10, 'start')
    s.line((x, 170), (x, 190)); s.dot(x, 190); s.line((x, 190), (170, 190)); s.t(176, 194, 'B', 12, 'start', bold=True)
    s.line((x, 190), (x, 206)); s.resv(x, 206, 50); s.t(x - 14, 236, 'R507', 10.5, 'end'); s.t(x + 14, 236, '680', 11, 'start')
    s.line((x, 256), (x, 270)); s.gnd(x, 270); s.t(x, 294, 'ISO_GND', 10.5)
    s.arrow(200, 112, 200, 182, red=True); s.t(208, 150, 'V', 12, 'start', red=True); s.t(217, 154, 'AB', 9, 'start', red=True)
    return s.html()

def sk_coupon():
    s = Sk(640, 120)
    for y, L, lab in ((30, 250, '50 mm'), (84, 500, '100 mm')):
        s.rect(40, y - 9, 22, 18); s.rect(62 + L, y - 9, 22, 18); s.line((62, y), (62 + L, y))
        s.t(62 + L / 2, y - 8, lab + '   W = 0.35', 11); s.t(34, y + 4, 'SMA', 10, 'end'); s.t(90 + L, y + 4, 'SMA', 10, 'start')
    s.t(480, 34, 'same launch at every end,', 10.5); s.t(480, 48, 'so it cancels in the difference', 10.5)
    return s.html()

def sk_lmatch():
    s = Sk(310, 130)
    s.t(22, 44, '50 Ω', 11.5, bold=True); s.line((44, 40), (110, 40)); s.dot(110, 40)
    s.line((110, 40), (110, 60)).line((98, 60), (122, 60)).line((98, 67), (122, 67)).line((110, 67), (110, 86)); s.gnd(110, 86)
    s.t(128, 64, 'C215', 10.5, 'start'); s.t(128, 80, f'{f(R["lm"]["c"])} pF', 11, 'start', red=True)
    s.line((110, 40), (150, 40)); s.indh(150, 40, 50); s.line((200, 40), (236, 40)); s.t(150, 22, 'L204', 10.5); s.t(196, 22, f'{f(R["lm"]["l"],1)} nH', 11, red=True)
    s.blk(236, 22, 64, 36, 'IFA', '30 − j20', 11)
    return s.html()

# ------------------------------------------------------------------ sheets
S = []
def sheet(code, subject, body): S.append((code, subject, body))

hj = V['hj']; sn = V['sens']; dp = V['dp']; lm = R['lm']

# ---- 1 index (filled after all sheets exist)
sheet('IDX', 'INDEX AND CONVENTIONS', None)

# ---- 2
sheet('SYS-1', 'SYSTEM BLOCK DIAGRAM', h('What the board is') +
  p('Multi-protocol bridge. Wired side: CAN, isolated RS-485/422, RS-232. Network side: Ethernet, Wi-Fi, BLE, LoRa, USB.') +
  p('Bare-chip ESP32-S3 (2.4 GHz) and bare-chip SX1262 (915 MHz) on a controlled-impedance 4-layer stackup.') +
  sk_block() +
  h('Interfaces') +
  tbl(['Interface', 'Hardware', 'Sheet'], [
      ['CAN, classic, 250 kbit/s', 'TWAI + SN65HVD230, 2 × Phoenix MSTBA 4-pin', 'BUS-1'],
      ['RS-485 / RS-422, isolated', 'UART + ADM2587E, 2.5 kV rms', 'BUS-2'],
      ['RS-232', 'UART0 + MAX3232E', '—'],
      ['Ethernet 10/100', 'W5500 on SPI, HR911105A jack', 'DIG-2, RF-5'],
      ['Wi-Fi b/g/n + BLE', 'ESP32-S3, CLC match, PCB inverted-F', 'RF-2 … RF-6'],
      ['LoRa 915 MHz', 'SX1262 on SPI, TCXO, SMA', 'RF-6'],
      ['USB-C device', 'native USB, USBLC6-2', 'DIG-2'],
      ['Expansion', 'mikroBUS, Qwiic, 2×7 header, microSD', 'DIG-1'],
  ]) + nt('Source: docs/requirements.md draft 6, tools/schgen/design.py (schematic A-draft2).'))

# ---- 3 pin budget
sheet('SYS-2', 'PIN BUDGET, ESP32-S3FN8', h('Given') +
  p('QFN56 has 45 GPIO (0…21 and 26…48). The in-package flash uses GPIO27…32, chip pins 30…35, which stay open.') +
  e(f'usable = 45 − 6 = {box("39 GPIO")}') +
  h('Count') +
  tbl(['Function', 'Signals', 'Pins'], [
      ['USB', 'D+ D−', 2], ['CAN', 'TX RX', 2], ['RS-485/422', 'TX RX DE', 3], ['RS-232 (UART0)', 'TX RX', 2],
      ['On-board SPI', 'SCK MOSI MISO', 3], ['LoRa', 'NSS BUSY DIO1 NRESET', 4], ['Ethernet', 'CS INT', 2], ['microSD', 'CS', 1],
      ['Expansion SPI', 'SCK MOSI MISO', 3], ['mikroBUS', 'CS INT RST PWM AN', 5], ['mikroBUS UART', 'TX RX', 2],
      ['I2C (mikroBUS, Qwiic, header)', 'SDA SCL', 2], ['Boot button', 'GPIO0', 1], ['Status LED', 'DIN', 1], ['Header', 'CS2, IO', 2],
  ], 'tight') +
  e(f'assigned = 2+2+3+2+3+4+2+1+3+5+2+2+1+1+2 = {box("35")}') +
  e(f'spare = 39 − 35 = {box("4")} &nbsp; (GPIO3, 45, 46 on pads; GPIO48 on header pin 12) &nbsp; {ok()}') +
  h('Checks') +
  p(f'Strapping pins GPIO0 / 3 / 45 / 46: only GPIO0 is driven (boot button, 10 k pull-up). The other three go to pads only. {ok()}') +
  p(f'UARTs: 3 available, 3 used (RS-485, RS-232, mikroBUS). Console is on USB serial/JTAG. {ok()}') +
  p(f'SPI: two buses on purpose. On-board bus (LoRa, Ethernet, SD) never leaves the board. {ok()}') +
  nt('Full pin-by-pin table: sheet REF-1.'))

# ---- 4 power budget
rows = [[a, b] for a, b in P['L33']] + [['<b>Total, everything at once</b>', f'<b>{round(P["i33"]*1000)}</b>']]
sheet('PWR-1', 'POWER TREE AND LOAD BUDGET', sk_power() +
  cols(h('3.3 V rail, worst case (mA)') + tbl(['Load', 'mA'], rows, 'tight') +
       nt('Datasheet typical or peak figures. The expansion line is an allowance, not a measurement.'),
       h('Work back to the input') +
       e(f'P<sub>3V3</sub> = 3.3 × {f(P["i33"],3)} = {f(P["p33"])} W') +
       e(f'I<sub>5V→buck</sub> = {fr(f(P["p33"]), "0.90 × 5")} = {f(P["i5_buck3"],3)} A') +
       e(f'I<sub>5V</sub> = {f(P["i5_buck3"],3)} + 0.52 = {box(f(P["i5"]) + " A")}') +
       e(f'P<sub>in</sub> = {fr("5 × " + f(P["i5"]), "0.88")} = {f(P["pin"])} W') +
       e(f'I<sub>in</sub>(24 V) = {box(f(P["iin24"]) + " A")}') +
       e(f'I<sub>in</sub>(15 V) = {box(f(P["iin15"]) + " A")}') +
       nt('15 V is the eFuse undervoltage cut-off, so it is the highest input current the board can draw.'), '46%') +
  h('Margins') +
  tbl(['Stage', 'Rating', 'Worst-case load', 'Used'], [
      ['TLV62569 (3.3 V)', '2.0 A', f'{f(P["i33"])} A', f'{round(P["i33"]/2*100)} %'],
      ['TPS54360B (5 V)', '3.5 A', f'{f(P["i5"])} A', f'{round(P["i5"]/3.5*100)} %'],
      ['TPS26600 limit', '1.49 A', f'{f(P["iin15"])} A at 15 V', f'{round(P["iin15"]/P["ilim"]*100)} %'],
  ]) +
  p(f'Every stage runs below 60 % of its rating with all loads on at the same time. {ok()}') +
  nt('Efficiencies 0.88 and 0.90 are assumed from the datasheet curves. Measure both at bring-up and correct this sheet.'))

# ---- 5 input protection
sheet('PWR-2', 'INPUT PROTECTION (eFUSE)', h('Current limit (R113)') +
  e(f'I<sub>LIM</sub> = {fr("12", "R<sub>ILIM</sub> (kΩ)")} = {fr("12", "8.06")} = {box(f(P["ilim"]) + " A")}') +
  p(f'Device range is 0.1 to 2.23 A. Worst-case draw is {f(P["iin15"])} A (PWR-1), so the limit sits at {f(P["ilim"]/P["iin15"],1)} × load. {ok()}') +
  h('Under and overvoltage (UVLO, OVP pins tied to RTN)') +
  p('Tying both pins to RTN selects the factory thresholds:') +
  e(f'on above {box("15 V")} (1 V hysteresis) &nbsp;&nbsp; off above {box("33 V")} (2 V hysteresis)') +
  p(f'Window 15…33 V around a 24 V supply = −38 % / +38 %. A 24 V industrial rail is ±20 %, 19.2…28.8 V. {ok()}') +
  h('Output ramp and inrush (C114 = 22 nF)') +
  e(f'{fr("dV", "dt")} = {fr("I<sub>dVdT</sub> × gain", "C<sub>dVdT</sub>")} = {fr("4.7 µA × 24.6", "22 nF")} = {f(P["slew"]/1000,2)} V/ms') +
  e(f't<sub>ramp</sub> = {fr("24 V", f(P["slew"]/1000,2) + " V/ms")} = {box(f(P["tramp"]*1000,1) + " ms")}') +
  e(f'C on +24V = 4.7 + 4.7 + 0.1 = 9.5 µF') +
  e(f'I<sub>inrush</sub> = C × {fr("dV", "dt")} = 9.5 µF × {f(P["slew"]/1000,2)} V/ms = {box(f(P["iinr"]*1000,0) + " mA")} &nbsp; {ok("far below the limit")}') +
  h('Surge clamp (D102 SMBJ33CA) against the 60 V parts') +
  tbl(['', 'Volts'], [['Stand-off, no conduction', '33.0'], ['Breakdown, minimum', '36.7'], ['Clamp at rated peak current', '53.3'],
                      ['TPS26600 input rating', '±60'], ['TPS54360B input rating', '60']], 'tight') +
  e(f'margin = 60 − 53.3 = {box("6.7 V")} &nbsp; {ok()}') +
  p('Bidirectional TVS, so a reversed supply does not conduct through it. The eFuse blocks reverse input down to −60 V.') +
  h('Dissipation in the eFuse (R<sub>ON</sub> = 150 mΩ, R<sub>θJA</sub> = 38.6 °C/W)') +
  e(f'normal: {f(P["iin24"])}² × 0.15 = {f(P["pfuse"]*1000,0)} mW → ΔT = {f(P["pfuse"]*38.6,1)} °C') +
  e(f'at the limit: 1.49² × 0.15 = {f(1.49**2*0.15*1000,0)} mW → ΔT = {box(f(1.49**2*0.15*38.6,0) + " °C")} &nbsp; {ok()}') +
  flag('No backstop fuse is fitted. If the eFuse fails shorted there is nothing behind it. Decide before ordering.'))

# ---- 6 5V buck
sheet('PWR-3', '5 V BUCK, TPS54360B', h('Output voltage (R102, R103)') +
  e(f'V<sub>OUT</sub> = V<sub>REF</sub> × (1 + {fr("R102", "R103")}) = 0.8 × (1 + {fr("53.6 k", "10.2 k")}) = {box(f(B["vout"],3) + " V")}') +
  h('Switching frequency (R101)') +
  e(f'f<sub>SW</sub> = 92417 × R<sub>T</sub><sup>−0.991</sup> = 92417 × 196<sup>−0.991</sup> = {box(f(B["fsw"],0) + " kHz")}') +
  nt(f'For exactly 500 kHz, R<sub>T</sub> = 101756 × 500<sup>−1.008</sup> = {f(B["rt_ideal"],1)} kΩ. 196 k is the nearest E96 value.') +
  h('Duty cycle and minimum on-time') +
  e(f'D(24 V) = {fr("5.00", "24")} = {f(B["d24"],3)} &nbsp;&nbsp;&nbsp; D(33 V) = {fr("5.00", "33")} = {f(B["d33"],3)}') +
  e(f't<sub>ON</sub>(33 V) = {fr(f(B["d33"],3), f(B["fsw"],0) + " kHz")} = {box(f(B["ton_min"]*1e9,0) + " ns")} &nbsp; &gt; 135 ns minimum &nbsp; {ok()}') +
  h('Inductor (L101 = 10 µH, 4 A)') +
  e(f'L<sub>MIN</sub> = {fr("V<sub>IN</sub> − V<sub>OUT</sub>", "I<sub>OUT</sub> × K<sub>IND</sub>")} × {fr("V<sub>OUT</sub>", "V<sub>IN</sub> × f<sub>SW</sub>")} = {fr("33 − 5", "3.5 × 0.3")} × {fr("5", "33 × 494 k")} = {box(f(B["lmin"]*1e6,1) + " µH")} &nbsp; {ok("10 µH fitted")}') +
  e(f'ΔI<sub>L</sub> = {fr("V<sub>OUT</sub> (V<sub>IN</sub> − V<sub>OUT</sub>)", "V<sub>IN</sub> × L × f<sub>SW</sub>")} = {fr("5 × (33 − 5)", "33 × 10 µ × 494 k")} = {box(f(B["dil33"]) + " A p-p")} &nbsp; ({f(B["dil24"])} A at 24 V)') +
  e(f'I<sub>PEAK</sub> = 1.5 + {fr(f(B["dil33"]), "2")} = {box(f(B["ipk"]) + " A")} &nbsp; &lt; 4 A inductor, &lt; 4.5 A switch limit &nbsp; {ok()}') +
  h('Output ripple (C105…C107 = 3 × 22 µF)') +
  p('X7R 1210 at 5 V bias keeps about 75 % of its value: C = 3 × 22 × 0.75 ≈ 50 µF.') +
  e(f'ΔV = {fr("ΔI<sub>L</sub>", "8 × f<sub>SW</sub> × C")} = {fr(f(B["dil33"]), "8 × 494 k × 50 µ")} = {box(f(B["vrip"]*1000,1) + " mV p-p")} &nbsp; {ok()}') +
  h('Enable divider (R105, R106)') +
  e(f'V<sub>START</sub> = R105 × ({fr("V<sub>ENA</sub>", "R106")} − I<sub>1</sub>) + V<sub>ENA</sub> = 294 k × ({fr("1.2", "43.2 k")} − 1.2 µ) + 1.2 = {box(f(B["vstart"]) + " V")}') +
  e(f'V<sub>STOP</sub> = V<sub>START</sub> − I<sub>HYS</sub> × R105 = {f(B["vstart"])} − 3.4 µ × 294 k = {box(f(B["vstop"]) + " V")}') +
  nt('The eFuse only passes input above 15 V, so the buck always starts into a supply well above its own threshold.') +
  h('Catch diode (D103 B560C, 60 V 5 A)') +
  e(f'P ≈ V<sub>F</sub> × I<sub>OUT</sub> × (1 − D) = 0.5 × 1.5 × (1 − {f(B["d24"],3)}) = {box(f(B["pd"]) + " W")}'))

# ---- 7 compensation
sheet('PWR-4', '5 V BUCK COMPENSATION CHECK', h('Purpose') +
  p('Review item 5: are R104 = 13 k, C108 = 4.7 nF, C109 = 47 pF right for this output filter? Follow the datasheet procedure with this board\'s values and compare.') +
  h('Given') +
  p('V<sub>OUT</sub> = 5.0 V &nbsp; I<sub>OUT(max)</sub> = 3.5 A &nbsp; C<sub>OUT</sub> = 50 µF (derated) &nbsp; ESR ≈ 1 mΩ &nbsp; f<sub>SW</sub> = 494 kHz') +
  p('gm<sub>PS</sub> = 12 A/V &nbsp; gm<sub>EA</sub> = 350 µA/V &nbsp; V<sub>REF</sub> = 0.8 V') +
  h('Power stage') +
  e(f'f<sub>P(mod)</sub> = {fr("I<sub>OUT(max)</sub>", "2π × V<sub>OUT</sub> × C<sub>OUT</sub>")} = {fr("3.5", "2π × 5.0 × 50 µ")} = {box(f(B["fp"],0) + " Hz")}') +
  e(f'f<sub>Z(mod)</sub> = {fr("1", "2π × ESR × C<sub>OUT</sub>")} = {fr("1", "2π × 1 m × 50 µ")} = {box(f(B["fz"]/1e6,2) + " MHz")}') +
  h('Crossover: take the lower of the two') +
  e(f'f<sub>CO1</sub> = √( f<sub>P(mod)</sub> × f<sub>Z(mod)</sub> ) = {f(B["fco1"]/1e3,1)} kHz') +
  e(f'f<sub>CO2</sub> = √( f<sub>P(mod)</sub> × {fr("f<sub>SW</sub>", "2")} ) = √( {f(B["fp"],0)} × 247 k ) = {box(f(B["fco2"]/1e3,1) + " kHz")}') +
  h('Compensation parts') +
  e(f'R4 = {fr("2π × f<sub>CO</sub> × C<sub>OUT</sub>", "gm<sub>PS</sub>")} × {fr("V<sub>OUT</sub>", "V<sub>REF</sub> × gm<sub>EA</sub>")} = {fr("2π × 23.6 k × 50 µ", "12")} × {fr("5.0", "0.8 × 350 µ")} = {box(f(B["r4"]/1e3,1) + " kΩ")}') +
  e(f'C5 = {fr("1", "2π × R4 × f<sub>P(mod)</sub>")} = {fr("1", "2π × 10.9 k × " + f(B["fp"],0))} = {box(f(B["c5"]*1e9,1) + " nF")}') +
  e(f'C8 = larger of &nbsp; {fr("C<sub>OUT</sub> × ESR", "R4")} = {f(B["c8a"]*1e12,1)} pF &nbsp; and &nbsp; {fr("1", "π × R4 × f<sub>SW</sub>")} = {box(f(B["c8b"]*1e12,0) + " pF")}') +
  h('Compare with what is on the schematic') +
  tbl(['Part', 'Calculated', 'Fitted', 'Effect of the fitted value'], [
      ['R104 (R4)', f'{f(B["r4"]/1e3,1)} k', '13 k', f'crossover moves to {f(B["fco_fit"]/1e3,0)} kHz = f<sub>SW</sub> / {f(B["fsw"]*1e3/B["fco_fit"],0)}'],
      ['C108 (C5)', f'{f(B["c5"]*1e9,1)} nF', '4.7 nF', f'zero at {f(B["fz_fit"]/1e3,1)} kHz, against the {f(B["fp"]/1e3,1)} kHz load pole'],
      ['C109 (C8)', f'{f(B["c8b"]*1e12,0)} pF', '47 pF', f'pole at {f(B["fp_fit"]/1e3,0)} kHz, against f<sub>SW</sub>/2 = 247 kHz'],
  ]) +
  p(f'The fitted values land within about 20 to 30 % of the calculated ones, and they match the datasheet\'s own 5 V example (13 k). Crossover stays well under f<sub>SW</sub>/10 … /5. {ok("keep as drawn")}') +
  flag('Confirm on the bench with a load step (0.5 → 1.5 A) and look for ringing. Ceramic value under bias is the main unknown.'))

# ---- 8 3V3 buck + LEDs
sheet('PWR-5', '3.3 V BUCK AND RAIL LEDs', h('Output voltage (R108, R109), TLV62569') +
  e(f'V<sub>OUT</sub> = 0.6 × (1 + {fr("R108", "R109")}) = 0.6 × (1 + {fr("453 k", "100 k")}) = {box(f(T["vout"],3) + " V")}') +
  p(f'That is +0.5 % on 3.3 V. With 1 % resistors and a 2 % reference the rail stays inside 3.3 V ±4 %. {ok()}') +
  h('Inductor ripple (L102 = 2.2 µH, 3 A, f<sub>SW</sub> = 1.5 MHz)') +
  e(f'ΔI<sub>L</sub> = {fr("V<sub>OUT</sub> (V<sub>IN</sub> − V<sub>OUT</sub>)", "V<sub>IN</sub> × L × f<sub>SW</sub>")} = {fr("3.318 × (5 − 3.318)", "5 × 2.2 µ × 1.5 M")} = {box(f(T["dil"]) + " A p-p")}') +
  e(f'I<sub>PEAK</sub> = {f(P["i33"],3)} + {fr(f(T["dil"]), "2")} = {box(f(T["ipk"]) + " A")} &nbsp; &lt; 3 A inductor rating &nbsp; {ok()}') +
  h('Output ripple (C111, C112 = 2 × 22 µF, about 70 % under bias)') +
  e(f'ΔV = {fr("ΔI<sub>L</sub>", "8 × f<sub>SW</sub> × C")} = {fr(f(T["dil"]), "8 × 1.5 M × 31 µ")} = {box(f(T["vrip"]*1000,1) + " mV p-p")} &nbsp; {ok()}') +
  nt('ESR and layout inductance will add to this. The radios see the rail through their own filters (L201 / C201, FB301, FB401).') +
  gap() + h('Rail indicator LEDs') +
  e(f'I = {fr("V<sub>RAIL</sub> − V<sub>F</sub>", "R")}') +
  tbl(['LED', 'Rail', 'R', 'V<sub>F</sub> assumed', 'Current', 'Resistor power'], [
      ['D104', '24 V', 'R110 10 k', '2.0 V', f'{f(LED["i24"]*1000,1)} mA', f'{f(LED["p24"]*1000,0)} mW'],
      ['D105', '5 V', 'R111 1.5 k', '2.0 V', f'{f(LED["i5"]*1000,1)} mA', '6 mW'],
      ['D106', '3.3 V', 'R112 680', '2.0 V', f'{f(LED["i3_yg"]*1000,1)} mA', '2 mW'],
  ]) +
  p(f'R110 dissipates {f(LED["p24"]*1000,0)} mW in an 0603 rated 100 mW, 48 % of rating. At 33 V input it is {f((33-2)**2/10e3*1000,0)} mW.') +
  flag(f'The 2.0 V figure is for a yellow-green LED. A true-green (InGaN) part drops about 3.0 V, and D106 would then get only {f(LED["i3_g"]*1000,2)} mA from 3.3 V. Pick the LED part number, then recheck R112 (and the RJ45 LED resistors).') +
  gap() + h('Ethernet jack LEDs (R417, R418 = 330 Ω)') +
  e(f'I = {fr("3.3 − 2.0", "330")} = {box(f(LED["ieth"]*1000,1) + " mA")} per LED'))

# ---- 9 clocks, reset, I2C
sheet('DIG-1', 'CRYSTALS, RESET AND I2C', h('Crystal load capacitors') +
  e(f'C<sub>L</sub> = {fr("C1 × C2", "C1 + C2")} + C<sub>STRAY</sub> &nbsp;&nbsp; → &nbsp;&nbsp; with C1 = C2: &nbsp; C = 2 × (C<sub>L</sub> − C<sub>STRAY</sub>)') +
  tbl(['Crystal', 'Caps', 'C<sub>L</sub> spec', 'Stray', 'Calculated', 'Fitted', 'C<sub>L</sub> seen'], [
      ['Y201 40 MHz', 'C211, C212', '15 pF', '3 pF', '24 pF', '24 pF', f'{f(D["cl40"],1)} pF'],
      ['Y401 25 MHz', 'C412, C413', '20 pF', '3 pF', '34 pF', '33 pF', f'{f(D["cl25"],1)} pF'],
  ], 'tight') +
  p(f'Y201: 2 × (15 − 3) = 24 pF. &nbsp; {ok()} &nbsp;&nbsp; Y401: 2 × (20 − 3) = 34 pF, nearest value 33 pF gives 19.5 pF, 0.5 pF light. &nbsp; {ok()}') +
  nt('The 3 pF stray is an estimate. The 40 MHz crystal sets the Wi-Fi carrier, so trim C211/C212 from the measured frequency error.') +
  gap() + h('Reset RC on EN (R201 = 10 k, C210 = 1 µF)') +
  e(f'τ = R × C = 10 k × 1 µ = {box("10 ms")}') +
  e(f'time to reach 0.75 × V<sub>DD</sub>: &nbsp; t = −τ × ln(1 − 0.75) = {box(f(D["t_en"]*1000,1) + " ms")}') +
  p(f'The buck soft-start is much shorter than this, so EN rises after the rail is stable. Values are Espressif\'s recommended pair. Confirm on the scope at bring-up. {ok()}') +
  nt('The same net resets the W5500 (needs 500 µs low).') +
  gap() + h('I2C pull-ups (R205, R206 = 2.2 k to 3.3 V)') +
  e(f'sink current at low: &nbsp; I = {fr("3.3", "2.2 k")} = {box(f(D["i2c_sink"]*1000,1) + " mA")} &nbsp; ≤ 3 mA allowed &nbsp; {ok()}') +
  e('rise time 30 → 70 %: &nbsp; t<sub>r</sub> = 0.8473 × R × C<sub>BUS</sub>') +
  e(f'400 kHz (t<sub>r</sub> ≤ 300 ns): &nbsp; C<sub>BUS</sub> ≤ {fr("300 n", "0.8473 × 2.2 k")} = {box(f(D["cb400"]*1e12,0) + " pF")}') +
  e(f'100 kHz (t<sub>r</sub> ≤ 1000 ns): &nbsp; C<sub>BUS</sub> ≤ {box(f(D["cb100"]*1e12,0) + " pF")}') +
  p('A Qwiic cable is roughly 50 pF/m, so about 2 m of cable plus boards still meets 400 kHz.') +
  nt('Most Qwiic and mikroBUS boards carry their own pull-ups. Two boards with 4.7 k each bring the total to 1.1 k: 3.0 mA, right at the limit.') +
  gap() + h('Status LED level shift (U202 74AHCT1G125)') +
  e('WS2812B at 5 V needs V<sub>IH</sub> ≥ 0.7 × 5 = 3.5 V. The ESP32 drives 3.3 V: not enough.') +
  e(f'AHCT input threshold V<sub>IH</sub> = 2.0 V &lt; 3.3 V, output swings to 5 V. &nbsp; {ok()}'))

# ---- 10 USB / Ethernet misc
sheet('DIG-2', 'USB-C AND ETHERNET DETAILS', h('USB-C configuration channel (R401, R402 = 5.1 k to GND)') +
  p('5.1 k on each CC pin marks the board as a device. The voltage on CC tells what the host offers:') +
  e(f'V<sub>CC</sub> = 5 V × {fr("R<sub>d</sub>", "R<sub>d</sub> + R<sub>p</sub>")}') +
  tbl(['Host pull-up R<sub>p</sub>', 'Host offers', 'V<sub>CC</sub> calculated', 'Spec window'], [
      ['56 k', 'default USB', f'{f(D["cc"][56])} V', '0.25 … 0.61 V'],
      ['22 k', '1.5 A', f'{f(D["cc"][22])} V', '0.70 … 1.16 V'],
      ['10 k', '3.0 A', f'{f(D["cc"][10])} V', '1.31 … 2.04 V'],
  ]) +
  p(f'All three land inside their windows. {ok()} &nbsp; VBUS does not power the board, so the level is not read.') +
  nt('Shield: R403 1 M ∥ C401 4.7 nF to GND. DC-isolated shield with an RF path to ground.') +
 h('USB data pair') +
  p('Full speed, 12 Mbit/s. Fastest edge about 4 ns, so the knee frequency is about 0.5 / 4 ns = 125 MHz.') +
  e(f'λ at 125 MHz on this board = {fr("300 mm", "0.125 × √3.33")} ≈ 1300 mm') +
  p(f'The pair is under 50 mm, less than λ/20. Impedance is not critical at this speed. Route as a 90 Ω pair anyway (RF-5). {ok()}') +
 h('W5500 fixed values') +
  tbl(['Part', 'Value', 'Why'], [
      ['R404', '12.4 k 1 %', 'EXRES bias resistor, value fixed by the datasheet'],
      ['C410, C411', '4.7 µF, 10 nF', 'TOCAP and 1V2O pins, datasheet values'],
      ['R405…R407', '10 k up', 'PMODE[2:0] = 111, auto-negotiation'],
  ], 'tight') +
  h('Ethernet line network (WIZnet reference schematic)') +
  tbl(['Parts', 'Value', 'Job'], [
      ['R411, R412', '49.9 Ω 1 %', 'TXP and TXN to the analog rail: transmit termination'],
      ['R413, C414', '10 Ω, 22 nF', 'feed and decoupling of the TX centre tap'],
      ['C415, C416', '6.8 nF', 'in series with RXP and RXN'],
      ['R414, R415, C417', '82 Ω 1 %, 10 nF', 'RX pins to the RX centre tap, tap to ground'],
  ], 'tight') +
  e(f'TX pair sees 49.9 + 49.9 = {box("99.8 Ω")} &nbsp; against a 100 Ω line &nbsp; {ok()}') +
  flag('HR911105A LED pin order (pins 9/10 green, 11/12 yellow) not yet checked against its datasheet.') +
 h('Chassis connection (R419 1 M ∥ C419 1 nF 2 kV)') +
  p('Jack shield to logic ground through 1 nF rated 2 kV: passes RF, blocks DC and survives a cable ESD strike. 1 M bleeds static charge.'))

# ---- 11 CAN
sheet('BUS-1', 'CAN PORT', h('Given') +
  p('SN65HVD230 on 3.3 V. Classic CAN at 250 kbit/s (Robust IO default). Bit time = 1 / 250 k = 4 µs.') +
  p('Two connectors in parallel so the bus passes through. Termination R502 = 120 Ω through solder jumper JP501.') +
  h('Bus load') +
  e(f'two terminators, one at each end: &nbsp; R<sub>BUS</sub> = {fr("120 × 120", "120 + 120")} = {box("60 Ω")}') +
  p('Fit JP501 only when this board is at the end of the cable.') +
  h('Termination resistor power') +
  e(f'dominant, typical V<sub>DIFF</sub> = 2.0 V: &nbsp; P = {fr("2.0²", "120")} = {f(U["can_p_typ"]*1000,0)} mW') +
  e(f'dominant, maximum V<sub>DIFF</sub> = 3.0 V: &nbsp; P = {fr("3.0²", "120")} = {box(f(U["can_p_max"]*1000,0) + " mW")} &nbsp; &lt; 100 mW (0603) &nbsp; {ok()}') +
  nt('Dominant is on at most about half the time, so the average is half of this.') +
  h('Slope control (R501 = 10 k on RS)') +
  p('10 k sets the driver slew rate to about 15 V/µs (datasheet curve).') +
  e(f'edge time for a 2 V swing = {fr("2 V", "15 V/µs")} ≈ {box("0.13 µs")} = 3 % of a bit &nbsp; {ok()}') +
  p('Slower edges radiate less next to two radios. For 1 Mbit/s (1 µs bit) change R501 to 0 Ω.') +
  h('How long can the bus be at 250 kbit/s?') +
  p('The round trip must finish before the sample point (75 % of the bit). Cable delay 5 ns/m, about 150 ns per transceiver loop.') +
  e(f'L<sub>MAX</sub> = {fr("0.75 × 4000 ns − 2 × 150 ns", "2 × 5 ns/m")} = {box(f(U["can_len"],0) + " m")}') +
  p(f'The usual rule of thumb is 250 m at 250 kbit/s. Agrees. {ok()}') +
  h('Protection') +
  p('D501 NUP2105L: ±24 V working voltage on each line, so a short to the 24 V supply does not conduct through it.') +
  nt('The +V pin (pin 3) passes between J501 and J502 and joins the 5 V rail only if JP502 is bridged.'))

# ---- 12 RS485
sheet('BUS-2', 'ISOLATED RS-485 / RS-422', cols(
  h('Idle-line bias (R506, R507 = 680 Ω)') +
  p('With no driver on, the bias network sets V<sub>AB</sub>. Receivers without fail-safe need more than +200 mV to read idle as a 1.') +
  e(f'V<sub>AB</sub> = V<sub>ISO</sub> × {fr("R<sub>T</sub>", "R<sub>T</sub> + 2 × R<sub>B</sub>")}') +
  p('One terminator on the bus (120 Ω):') +
  e(f'V<sub>AB</sub> = 3.3 × {fr("120", "120 + 1360")} = {box(f(U["vab1"]*1000,0) + " mV")} &nbsp; {ok()}') +
  p('Terminated at both ends (60 Ω):') +
  e(f'V<sub>AB</sub> = 3.3 × {fr("60", "60 + 1360")} = {box(f(U["vab2"]*1000,0) + " mV")} &nbsp; &lt; 200 mV'),
  sk_bias(), '62%') +
  p('The ADM2587E itself is fail-safe (threshold −30 … −200 mV), so it reads idle correctly even at 0 V. The bias is for other nodes.') +
  e(f'R<sub>B</sub> for 200 mV into 60 Ω: &nbsp; R<sub>B</sub> ≤ {fr("1", "2")} × ({fr("3.3 × 60", "0.2")} − 60) = {box(f(U["rb_need"],0) + " Ω")}') +
  e(f'with 390 Ω: &nbsp; V<sub>AB</sub> = 3.3 × {fr("60", "60 + 780")} = {f(U["vab390"]*1000,0)} mV &nbsp; {ok()}') +
  flag('If a far node has no fail-safe and the bus is terminated at both ends, change R506 / R507 from 680 Ω to 390 Ω.') +
  h('Termination resistor power (R504, R505 = 120 Ω, 0603)') +
  e(f'typical drive 2.1 V: &nbsp; P = {fr("2.1²", "120")} = {f(U["pt_typ"]*1000,0)} mW') +
  e(f'maximum drive 3.6 V: &nbsp; P = {fr("3.6²", "120")} = {box(f(U["pt_max"]*1000,0) + " mW")} &nbsp; &gt; 100 mW rating of an 0603') +
  flag('Worst case is 8 % over an 0603 rating. Change R504 / R505 to 0805 (125 mW), or accept it as a datasheet-maximum corner.') +
  h('Isolation') +
  tbl(['', ''], [['Rated isolation', '2500 V rms for 1 minute (UL 1577)'], ['Working voltage', '524 V peak (VDE)'],
                 ['Supply current, 54 Ω load, ≤ 500 kbit/s', '125 mA typical from 3.3 V'], ['Isolated supply V<sub>ISO</sub>', '3.3 V typical']], 'tight nohead') +
  p('Layout rule: no copper on any layer under U502 between its two pin rows. SM712, bias and terminals all sit on the isolated side.') +
  nt('The isolated DC-DC switches at hundreds of MHz. It sits on the far side of the board from both antennas (RF measurement 6).'))

# ---- 13 stackup
sheet('RF-1', 'STACKUP', cols(
  h('JLC04161H-7628, 4 layer, 1.6 mm') + sk_stack(),
  h('Check the total') +
  e('copper: 0.035 + 0.0175 + 0.0175 + 0.035 = 0.105') +
  e('dielectric: 0.2104 + 1.065 + 0.2104 = 1.4858') +
  e(f'total = {box("1.59 mm")} &nbsp; {ok("1.6 nominal")}') +
  h('Layer use') +
  tbl(['', ''], [['L1', 'parts, RF traces, pairs'], ['L2', 'solid ground, no splits under RF'], ['L3', 'power pours (24 V, 5 V, 3.3 V)'], ['L4', 'pogo pads, short crossings']], 'tight nohead') +
  nt('Every RF trace and every pair on L1 references L2, 0.2104 mm below.'), '46%') +
  h('Prepreg dielectric constant') +
  p('JLC has published two values for 7628 prepreg: ε<sub>r</sub> = 4.4 (current calculator) and 4.6 (older page). Both are carried through RF-2.') +
  h('Why 7628 and not the thin 3313 build') +
  tbl(['', '7628 (h = 0.21)', '3313 (h ≈ 0.10)'], [
      ['50 Ω trace width', '≈ 0.35 mm', '≈ 0.17 mm'],
      ['Compared with an 0603 pad (0.8 mm) and the QFN RF pin (0.2 mm)', 'small width steps', 'large step at every part'],
      ['Effect of a 0.02 mm etch error', '±1.5 Ω', 'about twice that'],
  ]) +
  p('A wider trace means smaller discontinuities at each matching part and less sensitivity to etching. 7628 it is.') +
  flag('Order-day values must come from the JLC impedance calculator. It is not reachable from the cloud side; run it on the order page.') +
  flag('Decide whether to pay for JLC impedance control and the test report.'))

# ---- 14 microstrip
sheet('RF-2', '50 Ω MICROSTRIP ON L1', cols(
  h('Find') + p('Width W for Z<sub>0</sub> = 50 Ω on L1 over L2.') +
  h('Given') + p('h = 0.2104 mm &nbsp; t = 0.035 mm &nbsp; ε<sub>r</sub> = 4.4') +
  nt('Method: Hammerstad and Jensen (1980) with the strip-thickness correction. No solder mask in the model.'),
  sk_ustrip(), '50%') +
  h(f'Work at the solved width W = {f(V["w50_4.4"],3)} mm') +
  p('1. Extra width from the copper thickness:') +
  e(f'ΔW = {fr("t", "π")} × ln( 1 + {fr("4e", "(t/h) × coth²√(6.517 W/h)")} ) = {f(hj["dw"],4)} mm') +
  e(f'ΔW<sub>r</sub> = {fr("ΔW", "2")} × ( 1 + {fr("1", "cosh √(ε<sub>r</sub> − 1)")} ) = {f(hj["dwr"],4)} mm') +
  e(f'W<sub>e</sub> = {f(V["w50_4.4"],4)} + {f(hj["dwr"],4)} = {f(hj["we"],4)} mm &nbsp;&nbsp;&nbsp; u = {fr("W<sub>e</sub>", "h")} = {box(f(hj["u"],3))}') +
  p('2. Effective dielectric constant:') +
  e(f'a = 1 + {fr("1", "49")} ln {fr("u⁴ + (u/52)²", "u⁴ + 0.432")} + {fr("1", "18.7")} ln( 1 + ({fr("u", "18.1")})³ ) = {f(hj["a"],4)}') +
  e(f'b = 0.564 × ( {fr("ε<sub>r</sub> − 0.9", "ε<sub>r</sub> + 3")} )<sup>0.053</sup> = {f(hj["b"],4)}') +
  e(f'ε<sub>eff</sub> = {fr("ε<sub>r</sub> + 1", "2")} + {fr("ε<sub>r</sub> − 1", "2")} × ( 1 + {fr("10", "u")} )<sup>−ab</sup> = 2.7 + 1.7 × {f((1+10/hj["u"])**(-hj["a"]*hj["b"]),4)} = {box(f(hj["eeff"],3))}') +
  p('3. Impedance:') +
  e(f'F = 6 + (2π − 6) × exp( −(30.666/u)<sup>0.7528</sup> ) = {f(hj["f"],4)}') +
  e(f'Z<sub>01</sub> = 60 × ln( {fr("F", "u")} + √(1 + (2/u)²) ) = {f(hj["z01"],2)} Ω &nbsp; (air line)') +
  e(f'Z<sub>0</sub> = {fr("Z<sub>01</sub>", "√ε<sub>eff</sub>")} = {fr(f(hj["z01"],2), "√" + f(hj["eeff"],3))} = {box(f(hj["z0"],1) + " Ω")}') +
  h('Results') +
  tbl(['ε<sub>r</sub>', 'W for 50 Ω', 'ε<sub>eff</sub>', 'λ<sub>g</sub> at 2.442 GHz', 'λ<sub>g</sub> / 4'], [
      ['4.4', f'{f(V["w50_4.4"],3)} mm', f(V["ee_4.4"]), f'{f(V["lam_4.4"],1)} mm', f'{f(V["lam_4.4"]/4,1)} mm'],
      ['4.6', f'{f(V["w50_4.6"],3)} mm', f(V["ee_4.6"]), f'{f(V["lam_4.6"],1)} mm', f'{f(V["lam_4.6"]/4,1)} mm'],
  ]) +
  p(f'Solder mask over the trace pulls Z<sub>0</sub> down 1 to 2 Ω. A bare 0.35 mm trace calculates to {f(V["z_035"],1)} Ω, so with mask it lands on 50.') +
  e(f'{box("Design width W = 0.35 mm")} &nbsp; top-layer ground kept ≥ 0.5 mm away, via fence both sides') +
  flag('Replace 0.35 mm with the JLC calculator value on order day (microstrip and CPWG).'))

# ---- 15 sensitivity + mismatch
g45, g55 = R['trace'][45], R['trace'][55]
from calcs import rl_db, ml_db, vswr
sheet('RF-3', 'TOLERANCE AND MISMATCH LOSS', h(f'How far does Z<sub>0</sub> move with fab tolerance? (ε<sub>r</sub> = 4.4, W = {f(V["w50_4.4"],3)} mm)') +
  tbl(['Change', 'Z<sub>0</sub>', 'Shift'], [
      ['prepreg 0.02 mm thin', f'{f(sn["h_m"],1)} Ω', f'{f(sn["h_m"]-50,1)} Ω'],
      ['prepreg 0.02 mm thick', f'{f(sn["h_p"],1)} Ω', f'+{f(sn["h_p"]-50,1)} Ω'],
      ['trace 0.02 mm narrow', f'{f(sn["w_m"],1)} Ω', f'+{f(sn["w_m"]-50,1)} Ω'],
      ['trace 0.02 mm wide', f'{f(sn["w_p"],1)} Ω', f'{f(sn["w_p"]-50,1)} Ω'],
      ['ε<sub>r</sub> 4.6 instead of 4.4', f'{f(sn["er46"],1)} Ω', f'{f(sn["er46"]-50,1)} Ω'],
  ]) +
  p('Prepreg thickness is the largest term, and it is the one the fab controls, not the layout.') +
  nt(f'Cross-check: a published measurement on this JLC stackup found 50 Ω at 0.33 mm with a 0.508 mm coplanar gap. This model gives {f(V["z_033"],1)} Ω for 0.33 mm with no side ground, and side ground lowers it. Consistent.') +
  h('What does a ±10 % trace cost? (JLC tolerance: 45 … 55 Ω)') +
  e(f'Γ = {fr("Z − 50", "Z + 50")} &nbsp;&nbsp;&nbsp; return loss = −20 log |Γ| &nbsp;&nbsp;&nbsp; mismatch loss = −10 log (1 − |Γ|²)') +
  tbl(['Z', '|Γ|', 'Return loss', 'VSWR', 'Mismatch loss'], [
      ['45 Ω', f(g45, 4), f'{f(rl_db(g45),1)} dB', f(vswr(g45)), f'{f(ml_db(g45),3)} dB'],
      ['55 Ω', f(g55, 4), f'{f(rl_db(g55),1)} dB', f(vswr(g55)), f'{f(ml_db(g55),3)} dB'],
  ]) +
  e(f'worst case loss = {box(f(ml_db(g45),3) + " dB")} &nbsp; {ok("negligible")}') +
  p('The RF trace is 10 to 20 mm long, under λ<sub>g</sub>/3. Even at the tolerance limit it costs about a hundredth of a dB.') +
  p('<b>The trace is not the risk. The antenna match is.</b>') +
  h('Antenna match target: return loss ≥ 10 dB across 2400 … 2483.5 MHz') +
  e(f'|Γ| = 10<sup>−10/20</sup> = {box(f(R["g10"],3))}') +
  e(f'VSWR = {fr("1 + |Γ|", "1 − |Γ|")} = {fr("1.316", "0.684")} = {box(f(vswr(R["g10"]),2))}') +
  e(f'reflected power = |Γ|² = {box("10 %")} &nbsp;&nbsp;&nbsp; delivered = 90 %') +
  e(f'mismatch loss = −10 log (0.90) = {box(f(ml_db(R["g10"]),2) + " dB")}') +
  p('So meeting the 10 dB target costs less than half a dB of range budget. Going to 15 dB would only recover 0.32 dB more.') +
  tbl(['Return loss', '|Γ|', 'VSWR', 'Delivered', 'Loss'], [
      [f'{x} dB', f(10**(-x/20), 3), f(vswr(10**(-x/20))), f'{f((1-10**(-x/10))*100,1)} %', f'{f(ml_db(10**(-x/20)),2)} dB'] for x in (6, 10, 15, 20)], 'tight'))

# ---- 16 wavelengths
sheet('RF-4', 'WAVELENGTHS, VIAS, HARMONICS', h('Wavelengths') +
  e(f'λ<sub>0</sub> = {fr("c", "f")} &nbsp;&nbsp;&nbsp; λ<sub>g</sub> = {fr("λ<sub>0</sub>", "√ε<sub>eff</sub>")} &nbsp; with ε<sub>eff</sub> = {f(V["ee_4.4"])} (RF-2)') +
  tbl(['', '2.442 GHz (Wi-Fi centre)', '915 MHz (LoRa)'], [
      ['λ<sub>0</sub>, free space', f'{f(R["lam0_24"],1)} mm', f'{f(R["lam0_915"],1)} mm'],
      ['λ<sub>0</sub> / 4', f'{f(R["lam0_24"]/4,1)} mm', f'{f(R["lam0_915"]/4,1)} mm'],
      ['λ<sub>g</sub>, on the L1 microstrip', f'{f(R["lamg_24"],1)} mm', f'{f(R["lamg_915"],1)} mm'],
      ['λ<sub>g</sub> / 4', f'{f(R["lamg_24"]/4,1)} mm', f'{f(R["lamg_915"]/4,1)} mm'],
      ['λ<sub>g</sub> / 10, "electrically short"', f'{f(R["lamg_24"]/10,1)} mm', f'{f(R["lamg_915"]/10,1)} mm'],
  ]) +
  p(f'Rule used in layout: keep each matching network and its trace stubs under λ<sub>g</sub>/10, {f(R["lamg_24"]/10,1)} mm at 2.4 GHz. Parts sit shoulder to shoulder at the pin.') +
  h('PCB antenna') +
  p(f'A quarter-wave element in free space is {f(R["lam0_24"]/4,1)} mm. The inverted-F folds it and the FR-4 under the feed shortens it, so the TI SWRA117D pattern is used as drawn, with no copper on any layer under it.') +
  nt('The antenna is tuned on the finished board with the VNA (RF-6). Its length is not recalculated here.') +
  h('Ground via fence along RF traces') +
  p('Stitch closer than λ/20 in the dielectric at the highest frequency that matters: the Wi-Fi third harmonic.') +
  e(f'λ<sub>d</sub> = {fr("c", "f × √ε<sub>r</sub>")} = {fr("299.8", "7.326 × √4.4")} = {f(R["lamd_h3"],1)} mm') +
  e(f'pitch ≤ {fr(f(R["lamd_h3"],1), "20")} = {box(f(R["lamd_h3"]/20,2) + " mm")} &nbsp; → &nbsp; use {box("1.0 mm pitch")}') +
  h('Harmonics to look for') +
  tbl(['', 'Fundamental', '2nd', '3rd'], [
      ['Wi-Fi band centre', '2442 MHz', '4884 MHz', '7326 MHz'],
      ['LoRa', '915 MHz', '1830 MHz', '2745 MHz'],
  ]) +
  p(f'LoRa harmonics are all inside a 3 GHz analyzer. {ok()}') +
  p('The Wi-Fi third harmonic is beyond a 6 GHz analyzer and will be reported as not measured.') +
  nt('The LoRa third harmonic (2745 MHz) lands 260 MHz above the Wi-Fi band. One more reason the two RF sections sit on opposite sides of the board.'))

# ---- 17 diff pairs
sheet('RF-5', 'DIFF PAIRS, FIRST ESTIMATE', h('Find') +
  p('Starting geometry for the USB pair (90 Ω) and the Ethernet pairs (100 Ω) on L1 over L2.') +
  h('Method') +
  p('IPC-2141 edge-coupled microstrip. It is a rough formula, good to about ±10 %. It is here to give the layout a starting point.') +
  e(f'Z<sub>DIFF</sub> = 2 × Z<sub>0</sub> × ( 1 − 0.48 × e<sup>−0.96 s/h</sup> )') +
  h(f'Coupling factor at gap s = {f(dp["s"],2)} mm') +
  e(f'{fr("s", "h")} = {fr("0.20", "0.2104")} = {f(dp["s"]/V["h"],3)} &nbsp;&nbsp;&nbsp; 1 − 0.48 × e<sup>−{f(0.96*dp["s"]/V["h"],3)}</sup> = {box(f(dp["k"],3))}') +
  h('Single-line impedance each trace needs') +
  e(f'90 Ω pair: &nbsp; Z<sub>0</sub> = {fr("90", "2 × " + f(dp["k"],3))} = {f(dp["z0_90"],1)} Ω') +
  e(f'100 Ω pair: &nbsp; Z<sub>0</sub> = {fr("100", "2 × " + f(dp["k"],3))} = {f(dp["z0_100"],1)} Ω') +
  h('Width for that impedance (same model as RF-2)') +
  tbl(['Pair', 'Target', 'Z<sub>0</sub> per trace', 'Width W', 'Gap s'], [
      ['USB D+ / D−', '90 Ω', f'{f(dp["z0_90"],1)} Ω', box(f'{f(dp["w90"],2)} mm'), '0.20 mm'],
      ['Ethernet TX, RX', '100 Ω', f'{f(dp["z0_100"],1)} Ω', box(f'{f(dp["w100"],2)} mm'), '0.20 mm'],
  ]) +
  p('Both are comfortably above the JLC minimum trace and space (0.09 mm), so they are buildable as drawn.') +
  flag('These are estimates. The ordered widths and gaps come from the JLC calculator (edge-coupled, L1 over L2).') +
  h('How much does it matter?') +
  p('USB full speed: pair is under λ/20 (DIG-2). Not critical.') +
  p('Ethernet 100BASE-TX: 125 Mbaud MLT-3, energy mostly below about 100 MHz.') +
  e(f'λ<sub>g</sub> at 100 MHz = {fr("2998 mm", "√3.33")} ≈ 1640 mm &nbsp;&nbsp;&nbsp; λ<sub>g</sub>/20 ≈ {box("82 mm")}') +
  p(f'W5500 to jack is planned under 30 mm, so a ±10 % impedance error is harmless. Keep the pair short, symmetric and over solid L2. {ok()}') +
  h('Length matching inside a pair') +
  e(f'delay = {fr("√ε<sub>eff</sub>", "c")} = {fr("√3.33", "299.8 mm/ns")} = {f(1000*V["ee_4.4"]**0.5/299.79,2)} ps/mm') +
  p('100BASE-TX rise time is about 4 ns. Keeping skew under 1 % of that (40 ps) allows 6.6 mm of mismatch. Target: within 1 mm.'))

# ---- 18 L match + link
lo = R['lora']
sheet('RF-6', 'ANTENNA TUNING, LINK BUDGETS', cols(
  h('L-match worked example') +
  p('Boards ship with series parts 0 Ω and shunt parts not placed (NP). After the VNA measures the antenna, the match is calculated like this.') +
  p(f'<b>Example only.</b> Suppose the VNA reads Z<sub>ANT</sub> = 30 − j20 Ω at 2.442 GHz (|Γ| = {f(lm["g0"],2)}, return loss {f(rl_db(lm["g0"]),1)} dB).'),
  sk_lmatch(), '50%') +
  e(f'Q = √( {fr("R<sub>S</sub>", "R<sub>ANT</sub>")} − 1 ) = √( {fr("50", "30")} − 1 ) = {f(lm["q"],3)}') +
  e(f'series: X<sub>S</sub> = Q × R<sub>ANT</sub> = +{f(lm["xs"],1)} Ω needed, antenna already has −20 Ω → add +{f(lm["xadd"],1)} Ω') +
  e(f'L = {fr(f(lm["xadd"],1), "2π × 2.442 G")} = {box(f(lm["l"],1) + " nH")} &nbsp; (L204)') +
  e(f'shunt: X<sub>P</sub> = {fr("R<sub>S</sub>", "Q")} = {f(lm["xp"],1)} Ω capacitive &nbsp;&nbsp; C = {fr("1", "2π × 2.442 G × " + f(lm["xp"],1))} = {box(f(lm["c"],2) + " pF")} &nbsp; (C215)') +
  e(f'check: R<sub>ANT</sub> × (1 + Q²) = 30 × {f(1+lm["q"]**2,3)} = 50.0 Ω &nbsp; {ok()}') +
  nt('Nearest real parts: 3.0 nH and 1.0 pF. Then re-measure, because the parts and pads add their own parasitics.') +
  h('LoRa link budget, 915 MHz') +
  e(f'path loss, free space: &nbsp; L = 32.44 + 20 log f<sub>MHz</sub> + 20 log d<sub>km</sub> = {f(R["fspl915_1"],1)} dB + 20 log d<sub>km</sub>') +
  tbl(['', 'SF7, 125 kHz', 'SF12, 125 kHz'], [
      ['TX power at the SMA', '+22 dBm', '+22 dBm'],
      ['Antenna gain, each end', '+2 dBi', '+2 dBi'],
      ['Receiver sensitivity (datasheet)', f'{lo["SF7"]["sens"]} dBm', f'{lo["SF12"]["sens"]} dBm'],
      ['Maximum path loss = 22 + 2 + 2 − sensitivity', box(f'{lo["SF7"]["mpl"]} dB'), box(f'{lo["SF12"]["mpl"]} dB')],
      ['Free-space distance with 30 dB margin', f'{f(lo["SF7"]["d30"],0)} km', f'{f(lo["SF12"]["d30"],0)} km'],
  ], 'tight') +
  nt('Free space is the ceiling. On the ground, terrain and the radio horizon set the range, typically a few km. The 30 dB margin stands in for fading and obstructions.') +
  nt('US rule (FCC 15.247): 125 kHz LoRa channels must frequency-hop. Fixed-channel operation needs the 500 kHz bandwidth.') +
  h('Wi-Fi sanity check, 2442 MHz, 30 m line of sight') +
  e(f'L = 32.44 + 20 log 2442 + 20 log 0.03 = {f(R["fspl24_30m"],1)} dB') +
  e(f'P<sub>RX</sub> = +20 dBm + 2 + 2 − {f(R["fspl24_30m"],1)} = {box(f(R["wifi_30m"],1) + " dBm")}') +
  p('The fastest 802.11n rate needs roughly −75 dBm, so there is about 30 dB in hand. A 0.46 dB mismatch loss (RF-3) is small against that.') +
  flag('The LoRa TX and RX networks are copied part for part from the Semtech application schematic, but the values are still REF (PCB_E428V03A, 915 MHz). RF switch control polarity also open.'))

# ---- 19 coupon
sheet('RF-7', 'TEST COUPON: WHAT TO EXPECT', h('Lines on the breakaway coupon') +
  tbl(['Line', 'Width', 'Length', 'Calculated Z<sub>0</sub> (no mask)', 'Purpose'], [
      ['COUP1', '0.30 mm', '50 mm', f'{f(V["z_030"],1)} Ω', 'bracket low width'],
      ['COUP2', '0.35 mm', '50 mm', f'{f(V["z_035"],1)} Ω', 'the design width'],
      ['COUP3', '0.40 mm', '50 mm', f'{f(V["z_040"],1)} Ω', 'bracket high width'],
      ['COUP4', '0.35 mm', '100 mm', f'{f(V["z_035"],1)} Ω', 'loss per length, with COUP2'],
      ['COUP5', 'CPWG', '50 mm', 'from JLC', 'coplanar comparison'],
      ['COUP6', '0.35 mm', '50 mm', f'{f(V["z_035"],1)} Ω', 'no solder mask: mask effect'],
  ], 'tight') +
  sk_coupon() +
  h('Delay of the 50 mm line') +
  e(f't<sub>d</sub> = {fr("L × √ε<sub>eff</sub>", "c")} = {fr("50 × √3.33", "299.8")} = {box(f(R["td50"]*1000,0) + " ps")} &nbsp;&nbsp; phase at 2.442 GHz = 360° × {fr("50", f(R["lamg_24"],1))} = {f(360*50/R["lamg_24"],0)}°') +
  nt('Measured delay gives ε<sub>eff</sub> directly: ε<sub>eff</sub> = (c × t<sub>d</sub> / L)². Compare with 3.33.') +
  h('Expected loss at 2.442 GHz') +
  e(f'surface resistance: &nbsp; R<sub>S</sub> = √(π f µ<sub>0</sub> / σ) = {f(R["rs"]*1000,1)} mΩ per square') +
  e(f'conductor: &nbsp; α<sub>c</sub> ≈ 8.686 × {fr("R<sub>S</sub>", "Z<sub>0</sub> × W")} = 8.686 × {fr("0.0129", "50 × 0.373 mm")} = {f(R["ac"],1)} dB/m') +
  e(f'dielectric (tan δ = 0.02): &nbsp; α<sub>d</sub> = 27.3 × {fr("ε<sub>r</sub>", "ε<sub>r</sub> − 1")} × {fr("ε<sub>eff</sub> − 1", "√ε<sub>eff</sub>")} × {fr("tan δ", "λ<sub>0</sub>")} = {f(R["ad"],1)} dB/m') +
  e(f'total ≈ {box(f(R["at"],1) + " dB/m")} → 50 mm: {f(R["at"]*0.05,2)} dB, &nbsp;100 mm: {f(R["at"]*0.1,2)} dB, &nbsp;15 mm trace: {f(R["at"]*0.015,2)} dB') +
  nt('Smooth-copper estimate. Roughness adds 20 to 50 % to the conductor term, so expect to measure more.') +
  h('Two-line method: remove the connectors') +
  e(f'α = {fr("|S21|<sub>100 mm</sub> − |S21|<sub>50 mm</sub>", "50 mm")} &nbsp;&nbsp;&nbsp; expected difference ≈ {box(f(R["at"]*0.05,2) + " dB")}') +
  h('Can the VNA resolve impedance along a 50 mm line?') +
  e(f'time-domain resolution: &nbsp; Δx = {fr("c / √ε<sub>eff</sub>", "2 × span")}') +
  e(f'3 GHz span: Δx = {box(f(R["tdr3"],0) + " mm")} &nbsp;&nbsp;&nbsp; 6 GHz span: Δx = {box(f(R["tdr6"],0) + " mm")}') +
  flag(f'With a 3 GHz VNA a 50 mm line is under two resolution cells, and the SMA launches fill most of them. Read line impedance from the 100 mm line, or use a 6 GHz VNA (LiteVNA class).'))

# ---- 20 pin map
PM = [(0,5,'BOOT','Boot button','strap'),(1,6,'MB_AN','mikroBUS AN','ADC1'),(2,7,'MB_PWM','mikroBUS PWM',''),(3,8,'GPIO3_SPARE','spare pad','strap'),
 (4,9,'MB_INT','mikroBUS INT',''),(5,10,'MB_RST','mikroBUS RST',''),(6,11,'MB_CS','mikroBUS CS',''),(7,12,'EXP_SCK','expansion SPI clock',''),
 (8,13,'EXP_MOSI','expansion SPI MOSI',''),(9,14,'EXP_MISO','expansion SPI MISO',''),(10,15,'EXP_CS2','header chip select',''),
 (11,16,'SPI_MOSI','on-board SPI MOSI','SPI2'),(12,17,'SPI_SCK','on-board SPI clock','SPI2'),(13,18,'SPI_MISO','on-board SPI MISO','SPI2'),
 (14,19,'ETH_CS','W5500 chip select',''),(15,21,'ETH_INT','W5500 interrupt',''),(16,22,'SD_CS','microSD chip select',''),
 (17,23,'I2C_SDA','I2C data',''),(18,24,'I2C_SCL','I2C clock',''),(19,25,'USB_DN','USB D−',''),(20,26,'USB_DP','USB D+',''),
 (21,27,'LED_DIN','status LED data','5 V buf'),(26,28,'EXP_IO','header GPIO',''),(33,38,'LORA_NSS','SX1262 chip select',''),
 (34,39,'LORA_BUSY','SX1262 BUSY',''),(35,40,'LORA_DIO1','SX1262 interrupt',''),(36,41,'LORA_NRST','SX1262 reset',''),
 (37,42,'CAN_TX','CAN transmit',''),(38,43,'CAN_RX','CAN receive',''),(39,44,'RS485_TX','RS-485 transmit',''),
 (40,45,'RS485_RX','RS-485 receive',''),(41,47,'RS485_DE','RS-485 driver enable','10 k dn'),(42,48,'MB_TX','mikroBUS UART TX',''),
 (43,49,'RS232_TX','RS-232 TX, U0TXD','boot'),(44,50,'RS232_RX','RS-232 RX, U0RXD','1 k ser'),(45,51,'GPIO45_SPARE','spare pad','strap'),
 (46,52,'GPIO46_SPARE','spare pad','strap'),(47,37,'MB_RX','mikroBUS UART RX',''),(48,36,'GPIO48_SPARE','header pin 12','')]
half = (len(PM) + 1) // 2
def pmt(rows): return tbl(['IO', 'Pin', 'Net', 'Function', 'Note'], [[a, b, c, d_, e_] for a, b, c, d_, e_ in rows], 'tight small')
sheet('REF-1', 'ESP32-S3 PIN MAP', h('39 usable GPIO: 35 assigned, 4 spare') +
  cols(pmt(PM[:half]), pmt(PM[half:]), '50%') +
  nt('Chip pins 30 to 35 belong to the in-package flash and are left open. JTAG is reached over USB, so GPIO39 to 42 are free for buses.') +
  nt('Source: docs/pinmap.md, matched against U201 in tools/schgen/design.py.'))

# ---- 21 parts
sheet('REF-2', 'KEY PARTS', h('Integrated circuits') +
  tbl(['Ref', 'Part', 'LCSC', 'Job', 'Limit that matters'], [
      ['U201', 'ESP32-S3FN8', 'C2913196', 'processor, 2.4 GHz radio', '3.0 … 3.6 V'],
      ['U301', 'SX1262IMLTRT', 'C191341', 'LoRa radio', '+22 dBm, 118 mA'],
      ['U402', 'W5500', 'C32843', 'Ethernet MAC + PHY', '132 mA'],
      ['U502', 'ADM2587EBRWZ', 'C12081', 'isolated RS-485/422', '500 kbit/s, 2.5 kV'],
      ['U501', 'SN65HVD230DR', 'C12084', 'CAN transceiver', '1 Mbit/s'],
      ['U503', 'MAX3232EIPWR', 'C406863', 'RS-232', '250 kbit/s'],
      ['U103', 'TPS26600PWPR', 'C544399', 'eFuse', '±60 V, 2.23 A'],
      ['U101', 'TPS54360BDDAR', 'C524806', '24 → 5 V buck', '60 V, 3.5 A'],
      ['U102', 'TLV62569DBVR', 'C141836', '5 → 3.3 V buck', '5.5 V, 2 A'],
      ['U302', 'PE4259', 'C470892', 'LoRa RF switch', 'polarity open'],
      ['U401', 'USBLC6-2SC6', 'C7519', 'USB ESD', ''],
      ['U202', '74AHCT1G125', 'C7484', 'LED level shift', ''],
  ], 'tight') +
  h('Timing') +
  tbl(['Ref', 'Part', 'LCSC', 'Spec'], [
      ['Y201', 'YXC X322540MPB4SI', 'C9010', '40 MHz, 10 ppm, C<sub>L</sub> 15 pF'],
      ['Y401', 'YXC X322525MOB4SI', 'C9006', '25 MHz, C<sub>L</sub> 20 pF'],
      ['Y301', 'YXC OW2EL89CENUXFMYLC-32M', 'C22434888', '32 MHz TCXO, 3.3 V, into XTA through 220 Ω + 10 pF'],
  ], 'tight') +
  h('Protection and power passives') +
  tbl(['Ref', 'Part', 'Rating', 'Checked on'], [
      ['D102', 'SMBJ33CA', '33 V stand-off, 53.3 V clamp, bidirectional', 'PWR-2'],
      ['D101', 'B360A', '60 V 3 A Schottky across the eFuse output', '—'],
      ['D103', 'B560C', '60 V 5 A catch diode', 'PWR-3'],
      ['L101', '10 µH shielded', '4 A', 'PWR-3'],
      ['L102', '2.2 µH shielded', '3 A', 'PWR-5'],
      ['D501', 'NUP2105L', 'CAN lines, 24 V working', 'BUS-1'],
      ['D502, D503', 'SM712', 'RS-485 lines, −7 / +12 V asymmetric', 'BUS-2'],
  ], 'tight') +
  h('Hand-fitted after assembly') +
  p('RJ45 (HR911105A), Phoenix MSTBA 5.08 and MC 3.5 terminals, mikroBUS sockets, 2×7 header, SMA edge connectors.') +
  nt('Rules behind the choices: right part over cheapest part, name-brand originals, anything that may be reworked is 0603 or larger.') +
  nt('Source: docs/parts.md, docs/jlc-stock-check.md. Stock is rechecked when the BOM is uploaded.'))

# ---- 22 open items
sheet('REF-3', 'OPEN ITEMS', h('Raised by the calculations in this book') +
  tbl(['#', 'Sheet', 'Item', 'Action'], [
      [1, 'PWR-2', 'No backstop fuse behind the eFuse', 'decide'],
      [2, 'PWR-4', 'Buck compensation is calculated, not measured', 'load-step test'],
      [3, 'PWR-5', 'Rail LED resistors assume V<sub>F</sub> = 2.0 V', 'pick LED, recheck R112'],
      [4, 'BUS-2', 'RS-485 termination resistors 8 % over 0603 rating at maximum drive', 'change to 0805'],
      [5, 'BUS-2', 'Idle bias is 139 mV on a double-terminated bus', '390 Ω if needed'],
      [6, 'RF-7', '3 GHz VNA cannot resolve a 50 mm line in time domain', '100 mm line or 6 GHz VNA'],
  ], 'tight codes') +
  h('Carried from the schematic review (docs/schematic-review.md)') +
  tbl(['#', 'Item', 'Source of the answer'], [
      [7, 'LoRa TX and RX network values (topology copied, values still REF)', 'Semtech PCB_E428V03A'],
      [8, 'LoRa RF switch: control polarity, and whether PE4259 is still the part to buy', 'Semtech reference, LCSC'],
      [9, 'HR911105A LED pin order', 'Hanrun datasheet'],
      [10, 'ESP32-S3 supply filter, decoupling, crystal circuit', 'Espressif reference schematic'],
      [11, 'TCXO footprint', 'YXC datasheet'],
      [12, 'TPS26600 PWP land pattern, pad = RTN island', 'TI datasheet'],
      [13, 'SMBJ33CA stock', 'LCSC'],
      [14, 'ERC warnings in KiCad 10 not yet reviewed', 'KiCad on the Mac'],
  ], 'tight') +
  h('Needs the JLC order page') +
  tbl(['#', 'Item'], [
      [15, '50 Ω microstrip and CPWG geometry from the JLC impedance calculator (RF-2)'],
      [16, '90 Ω and 100 Ω pair geometry from the JLC calculator (RF-5)'],
      [17, 'Impedance control option and test report: yes or no (RF-1)'],
  ], 'tight') +
  h('Set by measurement after the boards arrive') +
  p('2.4 GHz chip-side and antenna-side match (RF-6). LoRa antenna-port match. 40 MHz load capacitors (DIG-1). Converter efficiencies (PWR-1).') +
  h('References') +
  nt('Datasheets: TI TPS2660, TPS54360B, TLV62569. ADI ADM2587E. Semtech SX1262. Espressif ESP32-S3. WIZnet W5500. NXP UM10204 (I2C).') +
  nt('Hammerstad and Jensen, "Accurate Models for Microstrip Computer-Aided Design", IEEE MTT-S 1980. IPC-2141A. USB Type-C spec.'))

# ---- index
idx_rows = [[i + 1, c, s.title() if False else s] for i, (c, s, _) in enumerate(S)]
half = (len(idx_rows) + 1) // 2
S[0] = ('IDX', 'INDEX AND CONVENTIONS',
  '<div class="title"><div class="t1">COMM-BRIDGE</div><div class="t2">Rev A design calculations</div>'
  '<div class="t3">CAN · RS-485/422 · RS-232 &nbsp;⇄&nbsp; Ethernet · Wi-Fi · BLE · LoRa · USB</div></div>' +
  h('Sheets') +
  cols(tbl(['#', 'Code', 'Subject'], idx_rows[:half], 'tight idx'), tbl(['#', 'Code', 'Subject'], idx_rows[half:], 'tight idx'), '50%') +
  h('How to read these sheets') +
  p(f'{box("boxed")} &nbsp; a result. &nbsp;&nbsp;&nbsp; {ok()} &nbsp; checked against a limit. &nbsp;&nbsp;&nbsp; <span class="flagi"><b>OPEN</b></span> &nbsp; not closed yet, listed again on REF-3.') +
  p('Part references (R113, C114 …) are the ones on schematic A-draft2. Datasheet constants and assumptions are named where they are used.') +
  h('Where the numbers come from') +
  tbl(['Source', 'What it holds'], [
      ['tools/calcbook/calcs.py', 'every calculation in this book, runnable'],
      ['tools/schgen/design.py', 'the schematic: parts, values, nets'],
      ['docs/requirements.md', 'requirements, scope, measurement plan'],
      ['docs/stackup.md', 'stackup and coupon definition'],
      ['docs/parts.md, jlc-stock-check.md, pinmap.md', 'part selection, LCSC numbers, pin assignment'],
      ['docs/schematic-review.md', 'what is still open in the schematic'],
  ], 'tight') +
  nt('Status: schematic draft 2, layout not started. Not released for fabrication.'))

# ------------------------------------------------------------------ page
def font(name): return base64.b64encode(open(os.path.join(HERE, 'fonts', name), 'rb').read()).decode()

CSS = '''
@font-face{font-family:'Playpen';src:url(data:font/woff2;base64,%(pl)s) format('woff2');font-weight:100 800;
 unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215;}
@font-face{font-family:'Playpen';src:url(data:font/woff2;base64,%(pg)s) format('woff2');font-weight:100 800;unicode-range:U+0370-03FF;}
@font-face{font-family:'Playpen';src:url(data:font/woff2;base64,%(pm)s) format('woff2');font-weight:100 800;
 unicode-range:U+2070-209F,U+2100-214F,U+2190,U+2192,U+2194-21FF,U+2200-22FF,U+2300-23FF,U+25A0-25FF;}
@font-face{font-family:'Archi';src:url(data:font/woff2;base64,%(ad)s) format('woff2');}
@page{size:8.5in 11in;margin:0}
*{box-sizing:border-box}
html{background:#5b5146}
body{margin:0;font-family:'Playpen','Comic Sans MS',cursive;color:var(--ink);--ink:#27313f;--red:#b5281c;--gl:rgba(46,139,87,.30);--gh:rgba(46,139,87,.62);--gd:#2f8f5b}
#book{transform-origin:top left}
.sheet{width:8.5in;height:11in;position:relative;overflow:hidden;margin:18px auto;background:#eef3da;
 background-image:radial-gradient(ellipse at 20%% 10%%,rgba(255,255,255,.35),transparent 60%%),radial-gradient(ellipse at 90%% 95%%,rgba(160,170,110,.18),transparent 55%%);
 box-shadow:0 6px 22px rgba(0,0,0,.45);page-break-after:always;break-after:page}
.grid{position:absolute;left:1.2in;top:1in;width:7in;height:9.6in;border:1.6px solid var(--gd);
 background-image:linear-gradient(var(--gh) 1.3px,transparent 1.3px),linear-gradient(90deg,var(--gh) 1.3px,transparent 1.3px),
 linear-gradient(var(--gl) 1px,transparent 1px),linear-gradient(90deg,var(--gl) 1px,transparent 1px);
 background-size:1in 1in,1in 1in,.2in .2in,.2in .2in;background-position:-1px -1px}
.marg{position:absolute;left:.3in;top:.4in;width:.9in;height:10.2in;border:1.6px solid var(--gd);border-right:none}
.hdr{position:absolute;left:1.2in;top:.4in;width:7in;height:.6in;border:1.6px solid var(--gd);border-bottom:none;display:flex}
.hdr>div{border-right:1.6px solid var(--gd);padding:3px 8px;position:relative;overflow:hidden;white-space:nowrap}
.hdr>div:last-child{border-right:none}
.hdr small{display:block;font:600 7.5px/1 Helvetica,Arial,sans-serif;letter-spacing:.08em;color:var(--gd)}
.hdr b{display:block;font:400 13.5px/1.25 'Archi';color:var(--ink);margin-top:8px}
.hdr .two{display:flex;gap:14px}
.mcode{position:absolute;left:.3in;top:.4in;width:.9in;height:.6in;border-bottom:1.6px solid var(--gd);text-align:center;font:400 19px/.6in 'Archi';color:var(--red)}
.hole{position:absolute;left:.52in;width:.3in;height:.3in;border-radius:50%%;background:#5b5146;box-shadow:inset 1.5px 2px 3px rgba(0,0,0,.55)}
.c{position:absolute;left:1.2in;top:1in;width:7in;height:9.6in;padding:.11in .2in 0 .2in;font-size:13.6px;line-height:.2in;font-weight:400}
.c h3{font:400 16.5px/.2in 'Archi';margin:.2in 0 0;letter-spacing:.02em;text-decoration:underline;text-decoration-thickness:1.4px;text-underline-offset:3px}
.c h3:first-child,.cols h3:first-child{margin-top:0}
.c p{margin:0}
.c p.e{padding-left:.4in;margin:.1in 0;line-height:.2in}
.c p.n{font-size:12px;color:#55606e;font-weight:300}
.c p.n:before{content:'» '}
.c p.gap{height:.1in}
.c p.flag{color:var(--red);margin:.06in 0 .04in;padding-left:.72in;text-indent:-.72in}
.flag b,.flagi b{font:400 12px/1 'Archi';border:1.5px solid var(--red);border-radius:9px 11px 8px 12px;padding:2px 6px 1px;margin-right:6px;letter-spacing:.05em;text-indent:0;display:inline-block;color:var(--red)}
.fr{display:inline-flex;flex-direction:column;vertical-align:middle;text-align:center;line-height:1.22;margin:0 2px;font-size:.93em}
.fr>span:first-child{border-bottom:1.3px solid currentColor;padding:0 4px 1px}
.fr>span:last-child{padding:0 4px}
.res{border:1.7px solid var(--red);border-radius:3px 5px 4px 6px;padding:1px 6px;font-weight:600;white-space:nowrap}
.ok{color:var(--red);white-space:nowrap;font-weight:500}
.ck{width:15px;height:13px;margin-right:3px;vertical-align:-1px;fill:none;stroke:var(--red);stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round}
sub,sup{font-size:.72em;line-height:0}
table{border-collapse:collapse;margin:.1in 0 .1in .2in;font-size:12.6px;line-height:.2in}
th,td{border:1.2px solid var(--ink);padding:0 7px;text-align:left;vertical-align:top}
th{font:400 12.5px/.2in 'Archi';border-bottom-width:2px}
table.tight td,table.tight th{padding:0 6px}
table.small{font-size:10.6px;margin-left:0;white-space:nowrap}
table.small td,table.small th{padding:0 3px;line-height:.2in}
table.small th{font-size:11px}
table.nohead tr:first-child{display:none}
table.codes td:nth-child(2),table.codes td:nth-child(4){white-space:nowrap}
.lam{width:.62em;height:.9em;vertical-align:-.08em;fill:none;stroke:currentColor;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}
table.idx{font-size:11.6px;white-space:nowrap}
table.idx td,table.idx th{padding:0 5px}
.cols{display:flex;gap:.15in;align-items:flex-start}
.cols table{margin-left:0}
svg.sk{display:block;margin:.05in auto;max-width:100%%;font-family:'Playpen'}
svg.sk path,svg.sk rect{stroke:var(--ink);stroke-width:1.5;fill:none;stroke-linecap:round;stroke-linejoin:round}
svg.sk rect[fill^=url]{fill:url(#hatch)}
svg.sk .r{stroke:var(--red)}
svg.sk text{fill:var(--ink);stroke:none}
svg.sk text.r{fill:var(--red);stroke:none}
svg.sk circle.f{fill:var(--ink)}
.title{text-align:center;margin:0}
.title .t1{font:400 42px/.6in 'Archi';letter-spacing:.06em}
.title .t2{font:400 24px/.4in 'Archi';text-decoration:underline;text-decoration-thickness:1.6px;text-underline-offset:5px}
.title .t3{font-size:13px;line-height:.2in;color:#55606e}
@media print{html{background:none}.sheet{margin:0;box-shadow:none}.hole{background:#fff;box-shadow:inset 0 0 0 1px #9aa}#book{transform:none!important;width:auto!important}}
'''

def page():
    n = len(S)
    out = []
    for i, (code, subj, body) in enumerate(S):
        out.append(f'''<section class="sheet" id="{code.lower()}">
<div class="marg"></div><div class="mcode">{code}</div>
<div class="hole" style="top:1.6in"></div><div class="hole" style="top:5.35in"></div><div class="hole" style="top:9.1in"></div>
<div class="hdr"><div style="width:1.7in"><small>PROJECT</small><b>{PROJECT}</b></div>
<div style="flex:1"><small>SUBJECT</small><b>{subj}</b></div>
<div style="width:.75in"><small>BY</small><b>{BY}</b></div><div style="width:1.05in"><small>DATE</small><b>{DATE}</b></div>
<div style="width:.7in"><small>SHEET</small><b>{i+1} / {n}</b></div></div>
<div class="grid"></div><div class="c">{body}</div></section>''')
    LAM = '<svg class="lam" viewBox="0 0 10 14"><path d="M1.2 1.6 Q3.6 0.6 4.8 4.2 L8.8 13 M5.3 5.6 L1.2 13"/></svg>'
    out = [o.replace('λ', LAM) for o in out]
    css = CSS % dict(pl=font('pp-latin.woff2'), pg=font('pp-greek.woff2'), pm=font('pp-math.woff2'), ad=font('ad-latin.woff2'))
    return f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>comm-bridge rev A design calculations</title>
<meta name="claude:search" content="Design calculation book for the comm-bridge rev A circuit board, drawn as hand calculations on green engineering paper. {n} sheets cover the power tree, input protection, buck converters, crystals, CAN and RS-485 ports, PCB stackup, 50 ohm microstrip, antenna matching, link budgets and the test coupon. Read it top to bottom or print it to PDF.">
<style>{css}</style></head><body>
<svg width="0" height="0" style="position:absolute"><defs>
<filter id="wob" x="-5%" y="-5%" width="110%" height="110%"><feTurbulence type="fractalNoise" baseFrequency="0.035" numOctaves="2" seed="7" result="n"/><feDisplacementMap in="SourceGraphic" in2="n" scale="2.6" xChannelSelector="R" yChannelSelector="G"/></filter>
<pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="#27313f" stroke-width="1.1"/></pattern>
</defs></svg>
<div id="book">{''.join(out)}</div>
<script>
(function(){{var b=document.getElementById('book');function fit(){{if(window.matchMedia('print').matches)return;var w=document.documentElement.clientWidth,s=Math.min(1,w/(8.5*96+24));b.style.transform=s<1?'scale('+s+')':'';b.style.width=s<1?(100/s)+'%':'';b.style.height=s<1?(b.scrollHeight*s)+'px':'';}}fit();addEventListener('resize',fit);}})();
</script></body></html>'''

if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', '..', 'docs', 'design-calcs.html')
    open(out, 'w').write(page())
    print(f'{len(S)} sheets -> {out}')
