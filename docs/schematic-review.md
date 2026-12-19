# comm-bridge: schematic draft 1, review list

Generated 19 Dec 2026 by tools/schgen/design.py. 262 parts on 7 sheets.
The netlist KiCad exports from the generated files was compared with
the intended nets: 157 nets, 0 mismatches. That proves the drawing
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
7. TCXO part number, pinout and footprint.
8. ERC in KiCad on the Mac (KiCad 7 on the build side has no ERC from
   the command line).

## Set by measurement after the boards arrive (TUNE)

- 2.4 GHz chip-side and antenna-side matching parts. Boards ship with
  series parts 0 ohm and shunt parts not fitted.
- LoRa antenna-port matching parts, same starting state.
- 40 MHz crystal load capacitors (set from the crystal's CL before
  ordering, trimmed after).

## Decisions made in this draft, for your review

- 24 V buck is TPS54360B (60 V, 3.5 A), replacing the 36 V LMR51430.
  TVS is SMBJ33A, which clamps below 60 V.
- Reverse-polarity protection is a series Schottky (B360A), as on
  Robust IO. A P-channel MOSFET would save about 0.15 W.
- RF matching parts are 0402, not 0201, so they can be changed by hand
  during tuning.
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

## Not in this draft

- Board outline, placement, routing.
- BOM with LCSC numbers for every line.
