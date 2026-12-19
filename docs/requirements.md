# comm-bridge: requirements and block-level plan

Status: draft 6, 19 Dec 2026. Rev A interface list frozen (see
"Rev A scope"). Part numbers and pin assignment are still open.
Draft 4 takes the CAN connector and the host interface from the
existing Robust-IO and can-gateway projects in ~/code.
Draft 3 changes the processor to the ESP32-S3 for pin count and adds
Ethernet, RS-232, microSD, a mikroBUS socket, a Qwiic connector and an
SPI/I2C header. It drops 802.15.4 and the second CAN controller, which
the ESP32-S3 does not have.

## Purpose

1. A multi-protocol bridge. Wired side: CAN, RS-485, RS-422, RS-232.
   Network side: Ethernet, Wi-Fi, Bluetooth LE, LoRa and USB. Devices
   on any wired port (Robust IO, the battery monitor board, Modbus
   equipment) appear to a host as JSON, so the host does not handle
   bus frames.
2. A starting point for new SPI and I2C parts. A chip or breakout on
   the expansion connectors can be driven from a script on the host
   through the same JSON interface, before any firmware is written
   for it.
3. An RF design exercise with measured results in two bands: a 2.4 GHz
   bare-chip radio with matching network and PCB antenna, and a
   915 MHz LoRa radio with its own matching and filter network, both on
   a controlled-impedance stackup.

## Rev A scope (frozen 19 Dec 2026)

Two tests decided what is in: the board has to be useful as a bridge,
and it has to produce evidence for the hardware skills being built
(RF layout, impedance control, stackup, grounding, mixed-signal,
analyzer use, design for test).

In, and why:

| Item                         | Useful | Skill it exercises                          |
|------------------------------|--------|---------------------------------------------|
| 2.4 GHz bare-chip radio, PCB antenna | yes | RF layout, matching, VNA tuning       |
| LoRa 915 MHz, bare SX1262    | yes    | Second RF band, filter and matching network |
| Controlled-impedance stackup, test coupon | - | Stackup planning, measured vs calculated |
| Ethernet (W5500)             | yes    | 100 ohm differential pairs, magnetics       |
| CAN, RS-232, microSD, USB    | yes    | Mixed-signal board with noisy and quiet zones |
| RS-485/RS-422, isolated      | yes    | Isolation barrier, creepage, split grounds  |
| mikroBUS, Qwiic, header      | yes    | -                                           |
| Two bucks next to two radios | -      | Grounding and coexistence, with a measurement |
| Test pads and bring-up runner| yes    | Design for test                             |

Added in this draft:
- RS-485/RS-422 is isolated. This port goes to third-party equipment
  on long cables with its own ground, which is where a non-isolated
  bridge fails in practice. CAN stays non-isolated: its bus partners
  (Robust IO, the battery monitor) share the 24 V supply.
- Design for test: pogo-pin pads for programming and the key nets on
  the bottom side, and a bring-up runner in the host tools that writes
  a report, as Robust IO has.

Out of rev A, with the reason:
- CAN FD, second CAN port: pins and firmware, no new hardware skill.
- EtherCAT, PROFIBUS, Linux, analog/digital/relay I/O: large scope,
  none of it is in the skill list.
- 802.15.4: not in the ESP32-S3.
- Isolated CAN, isolated RS-232, USB host: rev B list.

What this board does not cover:
- High-speed digital (DDR, multi-gigabit pairs). Nothing on an
  ESP32-S3 board runs fast enough. That is the compute module project.
- Microwave and mmWave (20 GHz and up).

## Relation to existing projects

- can-gateway (~/code/can-gateway): an exploratory draft from Nov 2026
  (Compute Module 5 carrier, generated schematic, no layout). It is
  not an active project. comm-bridge is its successor and is the only
  bridge board. Its part choices and connector conventions are used
  here as reference where they fit.
- Robust-IO (~/code/Robust-IO): its roadmap describes an ESP32-S3
  bridge with Wi-Fi/BLE to CAN, a web UI, MQTT, a CAN socket for
  hosts, one RS-485 port and LoRa. comm-bridge is that bridge as its
  own board.
- Host tools (~/code/Robust-IO/tools): the robustio Python package and
  the canweb app both reach the bus through python-can. There is no
  separate CAN to JSON bridge program today; canweb is the closest
  thing, and it runs on a Pi.

## Interfaces

| Interface       | Hardware                                  | Notes                              |
|-----------------|-------------------------------------------|------------------------------------|
| CAN             | ESP32-S3 TWAI + 3.3 V transceiver         | Classic CAN, one port              |
| RS-485 / RS-422 | UART + isolated full-duplex transceiver   | 4-wire, or 2-wire by solder bridge |
| RS-232          | UART + RS-232 transceiver                 | TX, RX, ground                     |
| Ethernet        | W5500 on SPI, RJ45 with magnetics         | 10/100                             |
| Wi-Fi           | ESP32-S3, 2.4 GHz b/g/n                   | Station and soft-AP                |
| Bluetooth LE    | ESP32-S3, same radio and antenna          | Provisioning, phone access         |
| LoRa            | SX1262 on SPI, 915 MHz                    | Second RF chain, SMA antenna       |
| USB             | USB-C, device                             | Programming, console, JSON link    |
| microSD         | Socket on SPI                             | Logging, configuration             |
| mikroBUS        | One socket, 3.3 V and 5 V                 | SPI, I2C, UART, INT, RST, PWM, AN  |
| Qwiic           | 4-pin JST-SH                              | I2C breakouts                      |
| Header          | 0.1 inch pin header                       | Expansion SPI, I2C, 2 GPIO, power  |

Left out of this revision:
- 802.15.4 (Thread/Zigbee): not in the ESP32-S3.
- Second CAN port and CAN FD: the ESP32-S3 has one classic CAN
  controller. An SPI CAN FD controller (MCP2518FD, as drawn in the
  can-gateway draft) is the route if CAN FD is wanted. Rev B list.
- Linux, EtherCAT, PROFIBUS and field I/O from the can-gateway draft:
  not carried over.
- Isolation on CAN and RS-232.
- USB host mode: needs a 5 V bus switch. The chip supports it.

## Processor and radio

ESP32-S3FN8, QFN56 (7 x 7 mm).

- 45 GPIO, 6 used by the 8 MB flash inside the package, 39 usable
- No external flash, so no fast SPI routing for memory
- Dual-core, 2.4 GHz Wi-Fi b/g/n and Bluetooth LE
- One CAN (TWAI) controller, three UARTs, two general-purpose SPI ports
- Full-speed USB OTG plus USB serial/JTAG
- 40 MHz crystal, with the series component on the crystal line that
  Espressif's schematic checklist calls for
- Four strapping pins restrict which signals can go where. Checked at
  pin assignment.

Pin budget (39 usable)

| Function                                  | Pins |
|-------------------------------------------|------|
| USB D+ / D-                               | 2    |
| CAN TX / RX                               | 2    |
| RS-485/422 TX / RX / DE                   | 3    |
| RS-232 TX / RX                            | 2    |
| On-board SPI (SCK MOSI MISO)              | 3    |
| LoRa NSS / BUSY / DIO1 / NRESET           | 4    |
| Ethernet CS / INT                         | 2    |
| microSD CS                                | 1    |
| Expansion SPI (SCK MOSI MISO)             | 3    |
| mikroBUS CS / INT / RST / PWM / AN        | 5    |
| mikroBUS UART TX / RX                     | 2    |
| I2C SDA / SCL (mikroBUS, Qwiic, header)   | 2    |
| Boot button                               | 1    |
| Status LED (one addressable RGB)          | 1    |
| Header: second chip select, one GPIO      | 2    |
| Total                                     | 35   |
| Spare                                     | 4    |

Two SPI buses on purpose: the on-board bus (LoRa, Ethernet, microSD)
never leaves the board, and the expansion bus goes to the mikroBUS
socket and header. A wiring mistake or a long jumper on the expansion
side cannot disturb the radio or the network port.

All three UARTs are used (RS-485/422, RS-232, mikroBUS). The console
is on USB serial/JTAG.

## Block plan

Power
- 24 V input on its own 2-pin 5.08 mm pluggable terminal, the same
  style as Robust IO's supply input
- The CAN connector's +V pin (5 V on Robust IO) is passed through
  between the two CAN connectors and is not used to power this board
  by default. A solder bridge can join it to the 5 V rail for a
  light configuration
- Input protection fitted on the board: an eFuse (reverse polarity,
  over/undervoltage, current limit with auto-retry) and a surge clamp
- Buck 24 V to 5 V: TPS54360B, rated 60 V and 3.5 A. 5 V feeds the
  mikroBUS socket, the status LED and the 3.3 V stage
- Buck 5 V to 3.3 V, 1.5 A class. Loads: radio transmit peaks,
  Ethernet, LoRa transmit, microSD, expansion boards
- LC filter on the chip's analog 3.3 V supply pins per Espressif's
  schematic checklist
- Status LED on 24 V, 5 V and 3.3 V
- USB 5 V does not back-feed the 24 V or 5 V rails

CAN
- Connector: Robust IO J4 pinout on a 4-pin 5.08 mm pluggable header
  (Phoenix MSTBA 2,5/4-G-5,08 footprint): 1 CANH, 2 CANL, 3 +V, 4 GND.
  Two of them in parallel so the bus passes through
- 3.3 V CAN transceiver, 120 ohm termination selectable by solder
  bridge
- Default bit rate 250 kbit/s, the Robust IO tools' default
- ESD protection on CANH and CANL

RS-485 / RS-422
- One isolated full-duplex transceiver with its own isolated supply.
  Four terminals (A, B, Y, Z) plus isolated ground
- Isolation barrier across the part: no copper on any layer under it,
  creepage kept between the field side and the logic side
- The isolated supply is a noise source in the hundreds of MHz. It is
  placed on the far side of the board from both radios and is included
  in RF measurement 6
- Default is 2-wire RS-485: two solder jumpers, bridged as built, join
  A to Y and B to Z
- RS-422 and 4-wire RS-485: cut both jumpers
- Driver enable from a GPIO, receiver always enabled
- 120 ohm termination and bias resistors selectable by solder bridge
- ESD/surge protection on all four lines

RS-232
- 3.3 V RS-232 transceiver with charge pump, TX, RX and ground on a
  terminal block
- ESD protection on both lines

Ethernet
- W5500 (MAC and PHY in one chip) on the on-board SPI bus, 25 MHz
  crystal
- RJ45 with integrated magnetics and link/activity LEDs
- 100 ohm differential pairs from the W5500 to the jack, short and
  length-matched, geometry from the JLC calculator
- Reset tied to the system reset

microSD
- Push-push socket on the on-board SPI bus

USB
- USB-C, device only, to the chip's USB pins
- ESD protection, 5.1 k resistors on CC1 and CC2

Expansion
- mikroBUS socket: expansion SPI, I2C, UART, CS, INT, RST, PWM, AN,
  3.3 V, 5 V, ground
- Qwiic connector on the same I2C bus, with pull-ups on the board
- Pin header carrying expansion SPI, a second chip select, I2C, one
  GPIO, 3.3 V, 5 V and ground, placed so a logic analyzer clips on
- Series resistors on the expansion SPI lines

2.4 GHz RF chain, in order from the chip
1. Chip-side CLC matching network, 0201 parts, placed at the pin
2. 50 ohm microstrip on L1
3. Path selector: one 0 ohm part on shared pads, fitted one way for the
   antenna and the other way for the test connector
4a. Antenna path: second CLC matching network at the antenna feed,
    then a PCB inverted-F antenna at the board edge with copper removed
    on all layers under it
4b. Test path: U.FL connector for conducted measurements
5. ESD protection footprint at the antenna feed

LoRa RF chain (915 MHz)
1. SX1262 bare chip, with the TCXO and the DC-DC inductor from
   Semtech's reference design
2. Transmit matching and harmonic filter network, receive matching
   network, and RF switch, starting from the reference design values
3. 50 ohm microstrip to an SMA edge connector for an external antenna
4. Kept on the opposite side of the board from the 2.4 GHz antenna

Placement rule: the two bucks, the Ethernet jack and the W5500 crystal
stay away from both RF sections. The 2.4 GHz antenna gets a board edge
to itself.

User interface
- Boot and reset buttons
- One addressable RGB status LED, plus the rail LEDs and the RJ45 LEDs

Design for test
- Bottom-side pogo pads: USB D+/D-, enable, boot, UART console, 24 V,
  5 V, 3.3 V, ground
- Bring-up runner in the host tools: programs the board, checks each
  rail, loops each port back, and writes a report

Mechanical and test (standing rules)
- Keystone 5015 test loops on CAN TX/RX, each UART, both SPI clocks,
  3.3 V, 5 V, enable and reset; larger test points on 24 V and ground;
  a ground point at each corner
- Four board mounting holes plus a separate set for an enclosure lid
- JLC assembly is SMT only. Hand-fitted after delivery: RJ45, terminal
  blocks, mikroBUS sockets, pin header, SMA connectors
- Breakaway test coupon section, defined in docs/stackup.md

## Firmware (ESP-IDF)

- First job: be a CAN interface that python-can can open, so the
  existing robustio CLI, dashboards, Modbus server and canweb run
  unchanged on a Mac or PC with the bridge as their adapter:
  - over USB as a gs_usb (candleLight) device
  - over Wi-Fi and Ethernet as a TCP CAN socket (socketcand or slcan
    over TCP; pick one at implementation)
- Second job: the bridge's own JSON interface (bus view, send, log,
  port configuration), reachable over Wi-Fi, Ethernet and USB with the
  same commands on each. canweb's HTTP API (/api/bus, /api/send,
  /api/log, /events) is the model for the CAN part
- MQTT publishing of decoded frames, as listed in the Robust IO
  roadmap
- Wi-Fi credentials provisioned over Bluetooth LE
- RS-485/RS-422 and RS-232: raw byte passthrough first, Modbus RTU to
  JSON second
- Expansion SPI and I2C: transaction commands (write these bytes, read
  N back, with chip select and speed as parameters), so a host script
  can drive a new chip directly
- LoRa: point-to-point link between two bridges first (a wired bus
  extended over LoRa). LoRaWAN is not planned
- microSD: bus traffic logging
- Over-the-air firmware update
- Build order: CAN over USB and Wi-Fi, then Ethernet, then the serial
  ports, then SPI/I2C commands, then LoRa, then SD logging. Each step
  is usable on its own

## RF measurement plan

These results are the point of the RF sections, so they are
requirements.

1. Coupon lines: impedance and loss against the calculated values.
2. 2.4 GHz conducted, through the U.FL path: transmit power and
   harmonics with the spectrum analyzer. The second and third
   harmonics are at 4.9 and 7.3 GHz; the third is out of reach of a
   6 GHz unit and will be stated as not measured.
3. Antenna match: S11 at the antenna feed across 2.40 to 2.4835 GHz
   before tuning, then after choosing matching values. Target: return
   loss better than 10 dB across the band.
4. Range check: received signal strength at fixed distances against a
   module-based ESP32-S3 board as the reference.
5. LoRa, conducted at the SMA: output power at 915 MHz, second and
   third harmonics (1.83 and 2.75 GHz), and S11 of the transmit path.
   All of this is within reach of a 3 GHz VNA and spectrum analyzer.
6. Wi-Fi receive sensitivity with Ethernet, the bucks and the isolated
   RS-485 supply running against all of them idle, to show whether the board's own noise
   costs range.

Equipment to buy: a VNA that covers 3 GHz or more (NanoVNA V2 or
LiteVNA class), a U.FL to SMA cable, and SMA calibration standards.

## Limits

- A bare-chip radio needs its own FCC certification before sale, and
  this board has two. It is for development and demonstration. A
  version for sale would use pre-certified modules on the same layout.
- LoRa frequency is 915 MHz (US band). Other regions need different
  matching values.
- No radiated emissions or antenna pattern measurements. Those need a
  chamber.

## Open questions

1. Connectors: Phoenix parts as on Robust IO rev A, or the LCSC-stocked
   equivalents its roadmap calls for. Same footprint either way.
2. TCP CAN protocol: socketcand or slcan over TCP.
3. Board outline and enclosure: no size constraint stated yet. With an
   RJ45, a mikroBUS socket and terminal blocks, expect roughly
   100 x 80 mm before layout.
4. Buck regulator part numbers for the 5 V and 3.3 V stages.
5. Power over Ethernet: not planned. Say if wanted, because it changes
   the jack and the input power stage.
6. Isolated RS-485 part: integrated transceiver with isolated power,
   or a digital isolator plus a separate isolated supply.
