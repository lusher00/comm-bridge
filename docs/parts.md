# comm-bridge: part selection

Status: draft 2, 19 Dec 2026. Draft 2 changes the 24 V buck to a 60 V part.

"Checked" means the part was found on LCSC/JLCPCB today with stock.
Stock moves daily, so every line is checked again when the BOM is
uploaded. "To confirm" means the part is chosen but its LCSC number
and stock have not been looked up yet.

## Main ICs (checked)

| Function              | Part                 | LCSC     | Package      | Notes |
|-----------------------|----------------------|----------|--------------|-------|
| Processor and 2.4 GHz | ESP32-S3FN8          | C2913196 | QFN56 7x7    | 8 MB flash in package |
| LoRa                  | SX1262IMLTRT         | C191341  | QFN24 4x4    | 150 to 960 MHz, +22 dBm, SPI |
| Ethernet              | W5500                | C32843   | LQFP48 7x7   | JLC extended part |
| RS-485/422, isolated  | ADM2587EBRWZ-REEL7   | C12081   | SOIC20 wide  | Signal and power isolation in one part, half or full duplex, 500 kbit/s, 3.3 V or 5 V supply. JLC extended part. About 6 to 8 USD each |
| CAN transceiver       | SN65HVD230DR         | C12084   | SOIC8        | 3.3 V, 1 Mbit/s |
| Buck 24 V to 5 V      | TPS54360BDDAR        | to confirm | SO PowerPAD-8 | 4.5 to 60 V in, 3.5 A, 500 kHz set by resistor. Replaces LMR51430 (36 V) |
| Buck 5 V to 3.3 V     | TLV62569DBVR         | C141836  | SOT-23-5     | 2.5 to 5.5 V in, 2 A, 1.5 MHz |

Notes on these choices

- ADM2587E runs from 3.3 V here, not 5 V. Its logic pins follow its
  supply, and the ESP32-S3 pins are not 5 V tolerant.
- ADM2587E limits the RS-485 port to 500 kbit/s. That covers Modbus
  RTU and most RS-485 equipment. It does not cover PROFIBUS at 1.5
  Mbit/s and above.
- 24 V buck: a 24 V industrial supply can carry surges well above
  36 V, so the regulator is a 60 V part and the input TVS (SMBJ33A)
  clamps below that. The LMR51430 checked earlier is rated 36 V and is
  no longer used.

## Supporting parts (to confirm)

| Function                     | Part or type                              | Notes |
|------------------------------|-------------------------------------------|-------|
| 40 MHz crystal               | 3225 or 2016, 10 ppm, load per Espressif  | Processor |
| 32 MHz TCXO                  | Type from Semtech's SX1262 reference design | LoRa frequency reference, powered from the SX1262 |
| LoRa RF switch               | SPDT switch from Semtech's reference design | Controlled by the SX1262 |
| LoRa matching and filter     | 0603 C0G capacitors, wire-wound inductors | Values from the 915 MHz reference design |
| 2.4 GHz matching             | 0603 C0G capacitors and inductors         | Starting values from Espressif's reference |
| 25 MHz crystal               | 3225                                      | W5500 |
| RJ45 with magnetics          | HR911105A                                 | Through-hole, hand-fitted |
| RS-232 transceiver           | MAX3232EIPWR (TI)                         | TSSOP16, ESD-protected version |
| USB ESD                      | USBLC6-2SC6                               | SOT-23-6 |
| CAN ESD                      | PESD2CAN or NUP2105L                      | SOT-23 |
| RS-485 line protection       | TVS array rated for RS-485, on the isolated side | |
| Input protection             | TPS26600PWPR eFuse (LCSC C544399), SMBJ33CA TVS, B360A | Reverse polarity, over/undervoltage, 1.5 A limit, auto-retry. No fuse |
| Inductors                    | 10 to 15 uH for the 5 V buck, 2.2 uH for the 3.3 V buck | Shielded |
| USB-C receptacle             | 16-pin USB 2.0 type                       | SMT |
| microSD socket               | Push-push                                 | SMT |
| Status LED                   | WS2812B-2020 with 74AHCT1G125 level shifter | Runs from 5 V |
| Rail and port LEDs           | 0603                                      | |
| U.FL connector               | Standard U.FL receptacle                  | 2.4 GHz test path |
| SMA edge-launch              | For 1.6 mm board                          | LoRa antenna and coupon lines, hand-fitted |
| Qwiic connector              | JST SH 4-pin, 1 mm                        | SMT |
| mikroBUS socket              | Two 1x8 2.54 mm female headers            | Through-hole, hand-fitted |
| CAN connectors               | Phoenix MSTBA 2,5/4-G-5,08                | Through-hole, hand-fitted |
| Other terminals              | Phoenix MSTBA 5.08 mm for 24 V, Phoenix MC 3.5 mm for RS-485 and RS-232 | Through-hole, hand-fitted |
| Test loops                   | Keystone 5015                             | SMT |
| Buttons                      | SMT tactile                               | Boot, reset |

## Decisions made (19 Dec 2026)

Rule from Ryan: use the right part, not the cheapest one.

1. RS-485/422 uses the isolated ADM2587E.
2. Connectors are the Phoenix parts used on Robust IO.
3. Where a line above offers a class of part, the name-brand original
   is chosen over a clone (TI, ADI, Nexperia, ST, Semtech, WIZnet).

## Not yet selected

Nothing. LoRa RF values come from the Semtech SX1262MB1CAS parts list and
Ethernet line values from the WIZnet W5500 reference. The 2.4 GHz match
is set on the VNA. See docs/schematic-review.md.
