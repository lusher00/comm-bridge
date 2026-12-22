# comm-bridge: schematic draft 2, review list

Generated 19 Dec 2026 by tools/schgen (design.py = parts and nets,
layout.py = placement and wiring). 267 parts on 7 sheets, drawn wired.
Render: docs/schematic-A-draft2.pdf.
The netlist KiCad exports from the generated files was compared with
the intended nets: 158 nets, 0 mismatches. That proves the drawing
matches the design script. It does not prove the design is right. The
items below are what still has to be closed.

## Open before layout (blocking)

1. Closed. LoRa RF network matches the Semtech SX1262MB1CAS circuit
   part for part, with values from its parts list (BOM V1a, in
   docs/ref/). Semtech fits 0402 parts and these are 0603, so the
   match and harmonics are confirmed on the VNA after assembly.
2. Closed. PE4259 is wired as the Semtech design: RF1 transmit, RF2
   receive, DIO2 on CTRL.
3. Closed. Ethernet line network is wired and valued as the WIZnet
   W5500 reference schematic (external magnetics, v1.1).
4. HR911105A LED pin order.
5. TPS54360B compensation values (R104, C108, C109) against the
   datasheet design example.
6. ESP32-S3 supply filter, decoupling and crystal circuit against
   Espressif's reference schematic.
7. TCXO footprint against the YXC OW2EL89CENUXFMYLC-32M datasheet
   (part chosen, LCSC C22434888: 1 NC, 2 GND, 3 OUT, 4 VDD, 3.3 V).
8. ERC in KiCad on the Mac (KiCad 7 on the build side has no ERC from
   the command line).
9. TPS26600PWPR (U103) footprint against the TI PWP land pattern. The
   exposed pad is RTN, on its own copper island, not GND.
10. SMBJ33CA (D102) stock at LCSC.

## Set by measurement after the boards arrive (TUNE)

- 2.4 GHz chip-side and antenna-side matching parts. Boards ship with
  series parts 0 ohm and shunt parts not fitted.
- LoRa match and antenna-port filter: fitted with the Semtech values, checked on the VNA.
- 40 MHz crystal load capacitors (set from the crystal's CL before
  ordering, trimmed after).

## Decisions made in this draft, for your review

- 24 V buck is TPS54360B (60 V, 3.5 A), replacing the 36 V LMR51430.
- Input protection is a TPS26600 eFuse (U103, LCSC C544399) in place of
  a fuse and series diode. It blocks a reversed supply down to -60 V,
  cuts off below 15 V and above 33 V (UVLO and OVP tied to RTN), limits
  at 1.5 A (R113 8.06k), ramps the output in about 5 ms (C114 22 nF)
  and retries by itself after a fault. R114 (not fitted) selects
  constant current limiting instead. FLT, IMON and SHDN are unused.
  There is no backstop fuse.
- Input TVS D102 is SMBJ33CA, bidirectional so a reversed supply does
  not conduct through it. D101 (B360A) sits across the eFuse output.
- Any part that may be changed by hand is 0603 or larger: all
  resistors, inductors, and the RF and small-value capacitors.
  Only fixed supply decoupling capacitors are 0402.
- Status LED runs from 5 V with a 74AHCT1G125 level shifter. The LED
  is specified for 3.7 V minimum.
- Each buck has a rail isolation link after its output capacitors and
  feedback divider: R115 on +5V, R116 on +3V3. They are 0R parts on a
  2512 footprint (metal-strip jumper, far above the rail current). A
  2512 was chosen over a bridged solder jumper because it lifts and
  refits cleanly many times, and a 2512 shunt can be fitted in its
  place to measure the rail current. With a link lifted the buck still
  regulates (its feedback is on the buck side), and the rail can be
  fed from the bench at TP102 or TP103, which sit on the load side
  with the rail LED.
- RS-485 bias resistors R506/R507 are 390R so the idle bus sits above
  the 200 mV receiver threshold with both terminations fitted.
  Terminations R504/R505 are 0805 for the dissipation.
- LEDs: every rail has one (24 V, 5 V, 3.3 V, the LoRa rail D301 and
  the isolated RS-485 supply D504, which returns to ISO_GND). D203 is a
  second status LED on GPIO48. CAN, RS-485 and RS-232 each have a TX
  (green) and RX (yellow) activity LED, driven through a 74LVC2G04
  (U601-U603) from the 3.3 V logic lines so the lines are not loaded.
  They light while a line is low, with no pulse stretching, so short
  frames show as a faint flicker.
- RS-485 defaults to 2-wire (solder jumpers bridged). Cut two jumpers
  for RS-422 or 4-wire.
- RS-232 uses the UART0 pins, so the boot ROM's messages appear on the
  RS-232 port at reset, and the same pins serve as the bring-up
  console pads.
- USB VBUS does not power the board.
- Coupon has six lines and twelve SMA footprints. Fit connectors only
  on the lines being measured.

## Changed in draft 2

- Every sheet is drawn with wires. Labels remain only where a signal
  leaves its block.
- Crystals chosen: 40 MHz YXC X322540MPB4SI (C9010, CL 15 pF, 24 pF
  load caps), 25 MHz YXC X322525MOB4SI (C9006, CL 20 pF, 33 pF caps).
- TCXO is a 3.3 V part, always on, fed from the LoRa rail through
  R305 (10 ohm, new) and C305. SX1262 DIO3 is unused.
- Sheets are laid out in titled blocks with one margin to the frame,
  one gap between blocks, and the title block corner kept clear.
- Drawing rules, enforced by the build: at least one grid square of
  straight wire at every pin and power symbol, a wire between all
  parts, no four-way junctions, nothing overlapping. A few wires cross
  without connecting where it cannot be avoided (Ethernet pairs at the
  W5500, CAN pass-through, RS-485 2-wire jumpers).

## Not in this draft

- Board outline, placement, routing.
- BOM with LCSC numbers for every line.
