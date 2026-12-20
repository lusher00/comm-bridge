# comm-bridge: requirements

Status: draft 7, 20 Dec 2026. Rev A scope frozen 19 Dec 2026.

Every line in this document is one of three things: a number the board
must meet, the source of that number, or the test that checks it. A
feature is on the board only if it carries a requirement below. Test
IDs (R1 to R6, H1 to H5, P1 to P5) are the labs in the qualification
lab book, and each one ends in a report with raw data in this
repository. "Calc" points to docs/design-calcs.pdf. Circuit detail is
in the schematic and docs/parts.md, pin assignment in docs/pinmap.md. A source marked
"proposed" is a limit set in this draft and not yet agreed.

## 1. Function

comm-bridge passes frames between four wired buses (CAN, RS-485/422,
RS-232, and SPI/I2C on the expansion connectors) and a host reached
over USB, Ethernet, Wi-Fi, Bluetooth LE or LoRa. The host sees JSON or
a standard CAN adapter and never handles bus frames itself.

Both radios are bare chips with matching networks designed on this
board, on a controlled-impedance stackup with a separate test coupon.
The RF requirements in sections 5 to 7 are checked on a VNA and a
spectrum analyzer and are part of the acceptance of rev A.

## 2. Power

| ID   | Requirement | Source | Test |
|------|-------------|--------|------|
| PWR1 | Runs from 15 to 33 V DC. Off below 15 V and above 33 V. | TPS26600 UVLO and OVP settings; 24 V industrial supply range | P3 |
| PWR2 | Survives a reversed supply to -60 V and restarts by itself when the fault clears. No fuse to replace. | TPS26600 rating | P3 |
| PWR3 | Input current limited to 1.5 A (R113 8.06k gives 1.49 A). Output ramps in 4.6 ms, inrush 50 mA into 9.5 uF. | Calc, eFuse sheet | P3 |
| PWR4 | Hot-plugging 24 V through 2 m of wire puts no downstream rail above its absolute maximum. TVS clamps below the 60 V rating of the buck. | SMBJ33CA, TPS54360B ratings | P3 |
| PWR5 | 5 V rail: 5.00 V, 1.5 A available, ripple under 50 mV p-p (calculated 4.4 mV). | Calc, load budget 1.36 A | P1 |
| PWR6 | 3.3 V rail: 3.32 V, 1.15 A load budget including 300 mA for expansion boards, ripple under 33 mV p-p. | Calc, load budget | P1 |
| PWR7 | Both bucks recover from a 25 to 75 percent load step at 1 A/us with at most one overshoot, at 16, 24 and 30 V input. | Stability criterion, phase margin near 60 degrees | P1 |
| PWR8 | 3.3 V supply impedance at the ESP32-S3 stays under the target impedance from 50 kHz to the package limit. | Calc, target impedance | P2 |
| PWR9 | Input power at full load budget is 7.8 W (0.32 A at 24 V, 0.52 A at 15 V). Measured value within 15 percent. | Calc; tolerance proposed | P3 |
| PWR10 | USB VBUS does not power or back-feed any rail. | Schematic | Rail voltages measured with USB only connected: 0 V |

## 3. Wired buses

| ID   | Requirement | Source | Test |
|------|-------------|--------|------|
| CAN1 | Classic CAN, 250 kbit/s default, 1 Mbit/s maximum. | Robust IO tools default; SN65HVD230 limit | P4 |
| CAN2 | Dominant level 1.5 to 3 V into 60 ohm, ringing settled before the sample point. | ISO 11898-2 | P4 |
| CAN3 | Connector pinout equals Robust IO J4 (1 CANH, 2 CANL, 3 +V, 4 GND) on two parallel Phoenix MSTBA 2,5/4-G-5,08, so the bus passes through. | Robust IO rev A | Continuity check; a Robust IO cable plugs in unchanged |
| CAN4 | 120 ohm termination selectable by solder bridge. Termination resistor dissipates 75 mW worst case. | Calc, bus sheet | P4 |
| CAN5 | Bus length to 270 m at 250 kbit/s by calculation. | Calc, bus sheet | Not tested at length; P4 reports the stub length where margin runs out |
| 485-1 | Isolated full-duplex port, 500 kbit/s maximum, at least 1.5 V differential into 54 ohm. | ADM2587E datasheet, TIA-485 | P5 |
| 485-2 | Signal and power isolation rated 2.5 kV rms by the ADM2587E. No copper on any layer under the part. | ADM2587E datasheet | Layout check. P5 runs traffic with the two grounds offset by a few volts. The 2.5 kV rating is not tested |
| 485-3 | 2-wire RS-485 as built (two solder jumpers bridged). Cutting both gives RS-422 or 4-wire. | Schematic | P5, both configurations |
| 485-4 | Idle-bus bias at least 200 mV. Calculated: 268 mV with one terminator, 139 mV with two, which fails. | Calc, bus sheet | P5 closes this: keep 680 ohm or change to 390 ohm |
| 485-5 | Termination resistors stay inside their power rating. Calculated 108 mW at maximum drive, over an 0603 rating. | Calc, bus sheet | P5 closes this: keep or change to 0805 |
| 232-1 | TX, RX and ground at RS-232 levels, at least +/-5 V into 3 kohm, 115.2 kbaud. | MAX3232E datasheet | Loopback, 1 MB of data, zero errors (proposed) |
| ESD1 | ESD or surge parts on every line that leaves the board: CAN, RS-485, RS-232, USB, antenna feed. | Schematic | BOM check. No ESD gun test is planned |

RS-485 is isolated and CAN is not, for a stated reason. The RS-485
port connects to equipment with its own ground over long cable, where
the ground difference can exceed the -7 to +12 V common-mode range of
a transceiver. The CAN partners (Robust IO, the battery monitor) share
this board's 24 V supply and ground.

## 4. Network, storage and expansion

| ID   | Requirement | Source | Test |
|------|-------------|--------|------|
| ETH1 | 10/100 Ethernet. Transmit amplitude 0.95 to 1.05 V, edges 3 to 5 ns matched within 0.5 ns, overshoot under 5 percent, jitter under 1.4 ns. | 100BASE-TX limits | H4 (pre-compliance, no certified fixture) |
| ETH2 | Zero errors in a throughput run over a short and a long cable. | H4 | H4 |
| ETH3 | 100 ohm differential pairs, W5500 to jack, geometry from the JLC calculator. | W5500 reference design | Layout check. The coupon has no differential line, so this impedance is not measured |
| SPI1 | On-board SPI (LoRa, Ethernet, microSD): positive setup and hold margin at the shipped clock rate, overshoot inside absolute maximum ratings. | W5500, SX1262, SD timing | H3 |
| SPI2 | Expansion SPI is a second bus that shares no trace with the on-board bus. A short or a long jumper on the expansion side does not stop LoRa, Ethernet or microSD. | Design rule | Short each expansion SPI line to ground in turn; on-board devices keep answering |
| I2C1 | I2C at 400 kHz with 2.2k pull-ups on the board, up to 160 pF of bus capacitance. | Calc, digital sheet | Rise time measured with a Qwiic breakout fitted: under 300 ns |
| USB1 | USB-C full-speed device. Enumerates on macOS, Windows and Linux without a driver install. | Proposed | Plug-in test on each |
| SD1  | microSD on the on-board SPI bus. | - | Read and write 100 MB, verify by checksum (proposed) |
| EXP1 | mikroBUS socket (SPI, I2C, UART, CS, INT, RST, PWM, AN, 3.3 V, 5 V), Qwiic connector, and a 0.1 inch header with expansion SPI, second chip select, I2C, one GPIO and both rails. | mikroBUS and Qwiic standards | One Click board and one Qwiic breakout read from a host script through FW5 |
| CLK1 | Frequency error: 40 MHz crystal within 25 ppm, 25 MHz crystal within the W5500 tolerance, LoRa TCXO within its specification. | 802.11, W5500 and TCXO datasheets | R6 |

## 5. Stackup and coupon

Stackup: JLCPCB 4-layer, 1.6 mm, JLC04161H-7628. Detail and the
reason for 7628 over 3313 are in docs/stackup.md.

| ID   | Requirement | Source | Test |
|------|-------------|--------|------|
| SI1  | 50 ohm lines measure 45 to 55 ohm. | JLC controlled-impedance tolerance | R2, H2 |
| SI2  | Coupon lines at 0.30, 0.35 and 0.40 mm measure within 10 percent of the calculated 56.1, 51.7 and 48.0 ohm. | Calc, microstrip sheet | R2 |
| SI3  | Effective permittivity within 10 percent of the calculated 3.33. | Calc | R2, from the phase difference of the 100 mm and 50 mm lines |
| SI4  | Loss at 2.44 GHz reported against the calculated 13.4 dB/m (0.67 dB per 50 mm). No pass limit; the result corrects the loss tangent used in the calc book. | Calc, coupon sheet | R2 |
| SI5  | The effect of solder mask is reported as the difference between the masked and unmasked 0.35 mm lines. Expected 1 to 2 ohm. | docs/stackup.md | R2 |
| SI6  | VNA calibration residual: load return loss better than 35 dB. This sets the uncertainty quoted in R2 to R4. | Lab book | R1 |

The coupon is a separate 100 x 44 mm board in the same order: one
100 mm line, five 50 mm lines (three widths, one CPWG, one without
mask). Its output is the trace width to use on the next revision.

## 6. 2.4 GHz radio

| ID   | Requirement | Source | Test |
|------|-------------|--------|------|
| RF1  | Antenna return loss 10 dB or better from 2400 to 2483.5 MHz, board in its enclosure. | Mismatch loss under 0.5 dB | R3 |
| RF2  | Matching values are computed from the measured antenna impedance. Boards ship with series parts 0 ohm and shunt parts not fitted. | - | R3 report shows the Smith chart before and after, and the values fitted |
| RF3  | Conducted transmit power at the U.FL port within 2 dB of the level set in firmware. | Proposed | Spectrum analyzer through the U.FL path |
| RF4  | Second harmonic (4.88 GHz, FCC restricted band) below -41 dBm EIRP, measured conducted. | FCC 15.209, pre-compliance only | Spectrum analyzer. The third harmonic at 7.33 GHz is reported as not measured if the analyzer stops at 6 GHz |
| RF5  | Received signal strength within 3 dB of an ESP32-S3 module board at 10 m and 30 m line of sight. Free-space prediction at 30 m is -46 dBm. | Calc, link sheet; tolerance proposed | Range check, both boards at the same spot |
| RF6  | One 0 ohm part selects antenna or U.FL, so every conducted number above is taken on the same board that later radiates. | Design rule | Schematic |

## 7. LoRa radio (915 MHz)

| ID   | Requirement | Source | Test |
|------|-------------|--------|------|
| LR1  | Output power at the SMA at least +20 dBm at the +22 dBm setting. | SX1262 +22 dBm less 2 dB for filter and switch (proposed) | R4 |
| LR2  | Harmonics at 2745, 3660 and 4575 MHz (FCC restricted bands) below -41 dBm EIRP. Second harmonic at 1830 MHz at least 20 dB below the carrier in 100 kHz. | FCC 15.209 and 15.247, pre-compliance only | R4 |
| LR3  | Supply current at each power setting within 15 percent of the datasheet figure (118 mA at +22 dBm). | SX1262 datasheet; tolerance proposed | R4 |
| LR4  | Sensitivity within 3 dB of the datasheet: -124 dBm at SF7 and -137 dBm at SF12, 125 kHz. | SX1262 datasheet | R5, level at 1 percent packet error over 1000 packets per step |
| LR5  | The match and filter use the Semtech SX1262MB1CAS values in 0603 where Semtech fits 0402. Any value changed to meet LR1 or LR2 is recorded with the measurement that required it. | docs/ref, Semtech BOM V1a | R4 |

## 8. Coexistence

The board has two switching regulators, an isolated DC-DC, a 25 MHz
and a 40 MHz crystal next to two receivers. The 23rd harmonic of
40 MHz (920 MHz) and the 37th harmonic of 25 MHz (925 MHz) fall inside
the 902 to 928 MHz LoRa band.

| ID   | Requirement | Source | Test |
|------|-------------|--------|------|
| COX1 | LoRa sensitivity drops less than 3 dB with Ethernet, Wi-Fi, both bucks and the isolated RS-485 supply active, against all of them idle. | Lab book | H5 (R5 repeated) |
| COX2 | Wi-Fi received signal strength and packet loss at a fixed 30 m position change by less than 3 dB and 1 percent between the same two states. | Proposed | Range check repeated |
| COX3 | Every emission found on the near-field scan from 100 kHz to 3 GHz is named by source and frequency. | Lab book | H5 |
| COX4 | Placement: bucks, Ethernet jack, W5500 crystal and the isolated supply are outside both RF sections. The 2.4 GHz antenna has an edge to itself with no copper on any layer under it. | Layout rule, tools/pcbgen/plan.py keep-outs | Layout check |

## 9. Test access and build

| ID   | Requirement | Source | Test |
|------|-------------|--------|------|
| DFT1 | Bottom-side pogo pads: USB D+/D-, enable, boot, UART console, 24 V, 5 V, 3.3 V, ground. A board is programmed and checked without soldering. | - | Bring-up runner completes on a bare assembled board |
| DFT2 | Keystone 5015 loops on CAN TX/RX, each UART, both SPI clocks, 3.3 V, 5 V, enable and reset. Larger points on 24 V and ground, and a ground point at each corner. | Probe access for P1, P4, P5, H3 | Each lab's probe point exists on the board |
| DFT3 | The bring-up runner programs the board, checks each rail within 5 percent, loops each port back and writes a report file. | Tolerance proposed | Report committed per board serial |
| BLD1 | Any part that may be changed during tuning or rework is 0603 or larger. Only fixed supply decoupling is 0402. | Hand rework with an iron | BOM check |
| BLD2 | JLC assembles SMT only. Hand-fitted and marked NP: RJ45, terminal blocks, mikroBUS sockets, pin header, SMA connectors. | JLC assembly rules | BOM and assembly drawing |
| MEC1 | Main board 100 x 100 mm, four mounting holes, four more for an enclosure lid. | Layout decision 19 Dec 2026 | Board outline |

## 10. Firmware

ESP-IDF project in firmware/. Each line is accepted by the test named.

| ID   | Requirement | Test |
|------|-------------|------|
| FW1  | Over USB the board is a CAN adapter that python-can opens (gs_usb). The robustio CLI, dashboards, Modbus server and canweb run unchanged. | robustio CLI reads a Robust IO board through the bridge with no code change |
| FW2  | The same adapter over Wi-Fi and Ethernet as a TCP CAN socket. | Same test over each link |
| FW3  | No frame loss at 250 kbit/s with the bus fully loaded, on USB and Ethernet. | 100,000 frames sent with a sequence counter, zero missing (proposed) |
| FW4  | JSON interface (bus view, send, log, port configuration) with identical commands over USB, Wi-Fi and Ethernet. | One host test script passes on all three links |
| FW5  | SPI and I2C transaction commands: write these bytes, read N back, chip select and clock rate as parameters. | A Qwiic sensor and a Click board are read from a host script with no firmware change |
| FW6  | RS-485/422 and RS-232: raw byte passthrough, then Modbus RTU to JSON. | Loopback, 1 MB, zero errors; a Modbus register read from a known device |
| FW7  | LoRa point-to-point link between two bridges carrying CAN frames. LoRaWAN is not planned. | Two boards, frames in one side out the other, loss rate reported against received signal level |
| FW8  | CAN traffic logged to microSD. | Log of a 100,000 frame run compared with the sent list (proposed) |
| FW9  | Wi-Fi credentials set over Bluetooth LE. MQTT publishing of decoded frames. Firmware update over the air. | Each demonstrated once, with the steps recorded |

Build order: CAN over USB and Wi-Fi, Ethernet, serial ports, SPI/I2C
commands, LoRa, SD logging.

## 11. Design choices and the number behind each

| Choice | Reason |
|--------|--------|
| ESP32-S3FN8, not ESP32-C6 | 35 signals are assigned (docs/pinmap.md). The S3 has 39 usable pins, the C6 at most 30. Flash is inside the package, so there is no fast memory routing. |
| W5500 | MAC and PHY in one part on SPI. The ESP32-S3 has no Ethernet MAC of its own. |
| ADM2587E | Signal and power isolation in one part, 3.3 V logic. Limits the port to 500 kbit/s, which covers Modbus RTU and excludes PROFIBUS at 1.5 Mbit/s. |
| TPS54360B (60 V) | A 24 V supply surges above the 36 V rating of the part first chosen. The TVS clamps under 60 V. |
| TPS26600 eFuse, no fuse | Sets PWR1 to PWR3 with resistors and recovers by itself. |
| 7628 stackup | A 50 ohm line is 0.35 mm wide, close to the pad width of the RF parts. On 3313 it is 0.17 mm, and a 0.02 mm etch error moves the impedance about twice as far. |
| Two SPI buses | SPI2 above. |
| U.FL test path on a shared-pad selector | RF6 above. |
| SMA for LoRa, PCB antenna for 2.4 GHz | A 915 MHz quarter wave is 82 mm in air and does not fit a 100 mm board edge beside the 2.4 GHz keep-out. The 2.4 GHz inverted-F fits in 22 x 6 mm. |
| Separate coupon board | SI1 to SI5 need every line to run edge to edge with an SMA at each end. Kept off the 100 x 100 mm outline (decision 20 Dec 2026). |

## 12. Not in rev A

| Item | Reason |
|------|--------|
| CAN FD, second CAN port | The ESP32-S3 has one classic CAN controller. CAN FD needs an MCP2518FD on SPI. No device on the present bus uses FD. |
| 802.15.4 (Thread, Zigbee) | Not in the ESP32-S3. |
| Isolated CAN, isolated RS-232 | Their bus partners share this board's ground. Rev B if that changes. |
| USB host | Needs a 5 V bus switch. |
| Power over Ethernet | Changes the jack and the input stage. |
| EtherCAT, PROFIBUS, Linux, analog and relay I/O | Each needs a different processor or PHY. |
| DDR and multi-gigabit pairs | Nothing on an ESP32-S3 runs that fast. Belongs to the compute module board. |
| Radiated emissions, antenna pattern, ESD gun, hipot | Need a chamber or equipment not on the bench. Reports say "pre-compliance" wherever a regulatory limit is quoted. |

## 13. Limits on use

- Two bare-chip radios mean the board has no FCC certification and is
  not for sale. A version for sale would use pre-certified modules.
- LoRa matching is for 915 MHz (US band).

## 14. Open items

1. Limits marked "proposed" above need a yes or a different number:
   PWR9, 232-1, USB1, SD1, RF3, RF5, LR1, LR3, COX2, DFT3, FW3, FW8.
2. 485-4 and 485-5 are expected to fail as designed. Decide before the
   order (390 ohm bias, 0805 termination) or after P5.
3. CPWG coupon geometry and the final 50 ohm width come from the JLC
   calculator on the order page.
4. TCP CAN protocol for FW2: socketcand or slcan over TCP.
5. Analyzer reach above 6 GHz decides whether RF4 covers the third
   harmonic.
