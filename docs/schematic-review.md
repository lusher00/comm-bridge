# comm-bridge: schematic draft 2, review list

Generated 19 Dec 2026 by tools/schgen (design.py = parts and nets,
layout.py = placement and wiring). 267 parts on 7 sheets, drawn wired.
Render: docs/schematic-A-draft2.pdf.
The netlist KiCad exports from the generated files was compared with
the intended nets: 160 nets, 0 mismatches. That proves the drawing
matches the design script. It does not prove the design is right. The
items below are what still has to be closed.

## Open before layout (blocking)

1. LoRa RF network (lora sheet, parts marked REF): values and exact
   topology from Semtech reference design PCB_E428V03A (SX1262,
   902-928 MHz). The sheet has a footprint ladder for transmit and
   receive; it has to be made to match the reference element for
   element.
2. LoRa RF switch: which port CTRL-high selects, and whether PE4259 is
   the part to buy or a current equivalent.
3. Ethernet line network (network sheet, parts marked REF): resistor
   and capacitor values from the WIZnet W5500 reference schematic.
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
- LoRa antenna-port matching parts, same starting state.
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
  resistors, inductors, and the REF, TUNE and small-value capacitors.
  Only fixed supply decoupling capacitors are 0402.
- Status LED runs from 5 V with a 74AHCT1G125 level shifter. The LED
  is specified for 3.7 V minimum.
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
