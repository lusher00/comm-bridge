# comm-bridge rev A: bring-up procedure and checklist

Use one copy of the checklist (section 9) per board. Write the board number on the
silkscreen box and in the header. Do the phases in order: each one protects the parts
used in the next. Stop at the first failure, write it down, and fix it before going on.

Numbers marked **(est.)** are my estimates, not measured values. Replace them with
board 1 results, which then become the baseline for board 2.

Deeper characterisation (RF, signal integrity, power) is in the lab book (labs R1-R6,
H1-H5, P1-P5). This document only checks that the board works.

## 0. What you need

| Item | Used for |
|---|---|
| Bench supply, 0-30 V, adjustable current limit | Phases 3-4 |
| DMM with continuity and diode test | Phases 1-4 |
| Scope, 2 channels, 100 MHz or better | Ripple, bus waveforms |
| USB-C cable to the Mac | Programming |
| Hot air + preheater, flux, 0.3 mm solder paste | D202 hand-fit |
| 50 ohm SMA load or antenna (915 MHz) | **Fit to J301 before any LoRa TX** |
| 2.4 GHz antenna is on the board (AE201), U.FL J201 only after moving R203 to R204 | Wi-Fi |
| CAN adapter, USB-RS485 adapter, USB-RS232 adapter, Ethernet switch, microSD card | Phase 7 |

Reference values from the schematic:

| Rail / part | Expected | Source |
|---|---|---|
| Input (J101) | 24 V nominal; eFuse UVLO 15 V, OVP 33 V | U103 TPS26600, UVLO/OVP tied to RTN |
| eFuse current limit | 1.5 A (12 / 8.06k) | R113 |
| +5V (U101 TPS54360B) | 5.00 V (0.8 V x (1 + 53.6k / 10.2k)); turns on near 9 V in | R102/R103, R105/R106 |
| +3V3 (U102 TLV62569) | 3.32 V (0.6 V x (1 + 453k / 100k)) | R108/R109 |
| +3V3_LORA | +3V3 through FB301 | |
| VISO (U502 isoPower) | 3.3 V, referenced to ISO_GND | ADM2587E datasheet |
| Rail LEDs | D104 24 V, D105 5 V, D106 3V3, D301 LoRa, D504 VISO | |

## 1. Incoming inspection (no power)

1. Check JLC's assembly against the CPL rotations: pin 1 of U101, U103, U201, U301, U401, U402, U501, U502, U503, U601-U603, D501-D503. Polarity of D101, D102, D103 and every LED.
2. Look at the 0.4 mm QFN (U201) and the 0.5 mm QFN/LQFP (U301, U402) under magnification for bridges and lifted pins.
3. Confirm NP parts are empty: R114, R204, C214, C215, D201, and D202 (hand-fit later).
4. Confirm jumpers: JP503 and JP504 bridged (2-wire RS-485). JP501, JP502, JP505-JP508 open.

## 2. Resistance checks (no power)

Measure each rail to its ground with the DMM, both probe polarities. The goal is
"not a short", not an exact number.

| From | To | Pass |
|---|---|---|
| J101 + (VIN_RAW) | GND | > 10 kohm (TVS D102 and eFuse input only) |
| +24V (TP101) | GND (TP104) | > 1 kohm |
| +5V (TP102) | GND | > 100 ohm **(est.)** |
| +3V3 (TP103) | GND | > 50 ohm **(est.)**, record value |
| VISO | ISO_GND | > 50 ohm **(est.)** |
| ISO_GND | GND | open (> 10 Mohm). This is the isolation barrier |
| EFUSE_RTN | GND | not 0 ohm. RTN must not be tied to GND |

Record the readings from board 1. Board 2 should match within about 20 %.

## 3. First power (current limited)

1. Set the supply to 24.0 V and the current limit to **100 mA**. Output off.
2. Connect J101 (pin 1 +24 V, pin 2 GND; check against the silkscreen).
3. Turn on. Watch the current for the first second.
   - Pass: current settles below the limit, D104, D105, D106, D301 and D504 light.
   - Expected idle input current about 40-100 mA at 24 V **(est.)**. If the supply sits in current limit, turn off and go back to phase 2.
4. Raise the limit to 500 mA once the board idles below 150 mA.

## 4. Rails

Measure at the test loops (alligator clips on TP101-TP107; GND loops TP104-TP107).

| Rail | Where | Pass |
|---|---|---|
| +24V | TP101 | Supply voltage minus < 0.2 V |
| +5V | TP102 | 4.90-5.10 V |
| +3V3 | TP103 | 3.23-3.40 V |
| +3V3_LORA | C301 | same as +3V3 within 50 mV |
| VISO | R506 VISO end | 3.1-3.5 V to ISO_GND |
| 5 V ripple | TP102, scope 20 MHz BW, tip-and-barrel | < 50 mV p-p **(est.)** |
| 3V3 ripple | TP103 | < 30 mV p-p **(est.)** |

Protection checks (do once, on board 1):

- Sweep the input from 0 to 24 V slowly. The eFuse should turn on near 15 V and +5V should start once the input passes about 9 V.
- Raise the input to 34 V with the limit at 200 mA. The eFuse should turn off (OVP 33 V). Return to 24 V; it should recover.
- Reverse polarity is **not** protected on rev A. Don't test it.

If a rail is wrong, lift its 0R link (R115 for 5 V, R116 for 3V3) to split the buck from
its loads. Then measure the buck unloaded, and inject the rail from the bench at TP102 or
TP103 to find which load is at fault.

## 5. Hand-fit D202 (WS2812B-2020)

Only after phase 4 passes, so a bad rail can't kill it.

1. Bake the LEDs if the bag has been open more than a week (MSL 3).
2. Paste the four pads, place with pin 1 (DO) at the marked corner, preheat, reflow with hot air.
3. Check: no bridge between pins, and pin 4 to pin 2 reads like the other 5 V loads.

## 6. MCU and programming

1. Plug USB-C into the Mac with 24 V on. The ESP32-S3 native USB should enumerate as "USB JTAG/serial debug unit" even when blank.
   - If not: hold BOOT (SW202), tap RESET (SW201), release BOOT, try again.
2. `idf.py -p <port> flash monitor` from firmware/. Pass: the boot log prints, flash size reads 8 MB.
3. Check the status LEDs: D203 (GPIO48) blinks, D202 shows colours.
4. Check the 40 MHz crystal: no "crystal" errors in the boot log. Wi-Fi scan finds the local access point.

## 7. Interfaces

| # | Interface | Test | Pass |
|---|---|---|---|
| 7.1 | USB | Enumerates, serial console works | No disconnects over 10 min |
| 7.2 | Ethernet (J403) | Link to a switch, DHCP, HTTP API from the Mac | Link LEDs on; `curl` gets a reply |
| 7.3 | microSD (J402) | Write and read back a 10 MB file | Checksum matches |
| 7.4 | CAN (J501/J502) | Close JP501 (120 ohm) or terminate externally. Send/receive with a USB-CAN adapter at 500 kbit/s | No error frames over 1000 frames; CAN TX/RX LEDs flash |
| 7.5 | RS-485 (J503) | 2-wire, JP505 closed for termination, JP507/JP508 for bias if the other end has none. Loop with USB-RS485 at 115200 | No byte errors over 10 kB; RS-485 TX/RX LEDs flash |
| 7.6 | RS-485 isolation | With the bus connected, ISO_GND to GND still open (DMM) | > 10 Mohm |
| 7.7 | RS-232 (J504) | Loop with USB-RS232 at 115200 | No byte errors over 10 kB; RS-232 TX/RX LEDs flash; TX swings > +/-5 V |
| 7.8 | mikroBUS / Qwiic / EXP | I2C scan with any Qwiic board fitted; toggle EXP pins | Device found; pins toggle |
| 7.9 | LoRa | **50 ohm load or antenna on J301 first.** Read SX1262 version register, then TX at 915 MHz, +14 dBm | Register reads back; TX seen on the SA/VNA at 915 MHz |
| 7.10 | Wi-Fi | Connect to the AP, iperf for 60 s | Stays connected; record throughput |

## 8. Pass criteria for rev A

Rev A passes bring-up when, on both assembled boards:

- Phases 1-4 pass with no rework other than D202.
- The firmware flashes over USB and boots from cold power-on 10 times out of 10.
- Every row in section 7 passes.
- The board idles at 24 V for 1 hour with no resets, and no part is hotter than about 60 C to the finger **(est.)**. Check U101, L101, D103 and U502.

Anything that needed rework goes into the rev B list with the board number and the fix.

## 9. Checklist (one per board)

Board # ____  Date ________  Supply ________  Firmware commit ________

**Inspection and resistance**
- [ ] 1.1 Pin 1 and polarity checked against the CPL
- [ ] 1.2 QFNs inspected, no bridges
- [ ] 1.3 NP parts empty
- [ ] 1.4 Jumpers: JP503/JP504 bridged, others open
- [ ] 2 VIN ____  +24V ____  +5V ____  +3V3 ____  VISO ____ (ohms)
- [ ] 2 ISO_GND to GND open
- [ ] 2 EFUSE_RTN not shorted to GND

**Power**
- [ ] 3 Idle current at 24 V: ____ mA
- [ ] 3 Rail LEDs D104 D105 D106 D301 D504 on
- [ ] 4 +24V ____  +5V ____  +3V3 ____  +3V3_LORA ____  VISO ____ (V)
- [ ] 4 5 V ripple ____ mV p-p   3V3 ripple ____ mV p-p
- [ ] 4 UVLO turns on at ____ V; +5V starts at ____ V (board 1 only)
- [ ] 4 OVP trips above 33 V and recovers (board 1 only)

**Hand-fit and MCU**
- [ ] 5 D202 fitted, no bridges
- [ ] 6.1 USB enumerates
- [ ] 6.2 Flashed, boot log OK, 8 MB flash
- [ ] 6.3 D203 blinks, D202 colours OK
- [ ] 6.4 Wi-Fi scan finds the AP

**Interfaces**
- [ ] 7.1 USB stable 10 min
- [ ] 7.2 Ethernet link, DHCP, HTTP reply
- [ ] 7.3 microSD 10 MB write/read OK
- [ ] 7.4 CAN 1000 frames, no errors
- [ ] 7.5 RS-485 10 kB loop, no errors
- [ ] 7.6 Isolation still open with bus connected
- [ ] 7.7 RS-232 10 kB loop, no errors, swing ____ V
- [ ] 7.8 Qwiic I2C device found, EXP pins toggle
- [ ] 7.9 LoRa register read, TX seen at 915 MHz (load fitted first)
- [ ] 7.10 Wi-Fi iperf ____ Mbit/s

**Sign-off**
- [ ] 8 Cold boot 10/10
- [ ] 8 1 hour idle, no resets, hottest part ____ (U101 / L101 / D103 / U502)
- [ ] Rework done: ________________________________
- [ ] Rev B notes: ________________________________
