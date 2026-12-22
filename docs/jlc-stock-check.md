# comm-bridge rev A: JLC stock check list (2026-12-19)

Type: E = extended (setup fee per unique part), B = basic. Every IC and connector on this board is extended.
"Confirm" = LCSC number found by search; check the stock and that it is the exact variant.

## ICs and semiconductors

| Ref | Part | LCSC | Type | Note |
|---|---|---|---|---|
| U201 | ESP32-S3FN8 | C2913196 | E | |
| U301 | SX1262IMLTRT | C191341 | E | |
| U402 | W5500 | C32843 | E | |
| U502 | ADM2587EBRWZ | C12081 | E | Most expensive part (~$6-8) |
| U101 | TPS54360BDDAR | C524806 | E | Stock not yet seen. Fallback TPS54360DDAR C44377 |
| U102 | TLV62569DBVR | C141836 | E | |
| U501 | SN65HVD230DR | C12084 | E | |
| U503 | MAX3232EIPWR | C406863 | E | |
| U302 | PE4259-63 | C470892 | E | LoRa RF switch |
| U202 | SN74AHCT1G125DBVR | C7484 | E | |
| D202 | WS2812B-2020 | C965555 | E | |
| U401 | USBLC6-2SC6 | C7519 | E? | Has been on the basic list; check |
| D501 | NUP2105LT1G (onsemi) | C14486 | E | |
| D502, D503 | SM712 | C12067 (Semtech SM712.TCT) | E | Many clones listed if out |
| Y301 | 32 MHz TCXO 3.3 V, YXC OW2EL89CENUXFMYLC-32M | C22434888 | E | |
| Y201 | 40 MHz crystal 3225, YXC X322540MPB4SI | C9010 | E | |
| Y401 | 25 MHz crystal 3225, YXC X322525MOB4SI | C9006 | E | |
| D101 | B360A (SMA) | search | E | 60 V 3 A Schottky |
| D103 | B560C (SMC) | search | E | 60 V 5 A Schottky |
| D102 | SMBJ33CA | search | E | Bidirectional |
| U103 | TPS26600PWPR | C544399 | E | eFuse, replaces the fuse F101 |
| D104-D106 | green LED 0603 | search | B | Basic part |

## Connectors

| Ref | Part | LCSC | Type | Note |
|---|---|---|---|---|
| J401 | HRO TYPE-C-31-M-12 | C165948 | E | |
| J403 | Hanrun HR911105A | C12074 | E | Through-hole, hand-fit unless JLC THT |
| J402 | Hirose DM3AT-SF-PEJM5 | C114218 | E | |
| J201 | Hirose U.FL-R-SMT-1(10) | C88373 | E | |
| J603 | JST SM04B-SRSS-TB (Qwiic) | C160404 | E | |
| J301, J701-J712 | SMA edge launch | not chosen | - | Hand-fit; any 1.6 mm edge-mount SMA |
| J101, J501, J502 | Phoenix MSTBA 5.08 | - | - | Hand-fit |
| J503, J504 | Phoenix MC 3.5 | - | - | Hand-fit |
| J601, J602, J604 | 2.54 mm socket / header | - | - | Hand-fit |
| SW201, SW202 | TL3342 tact switch | search | E | |

## Passives that are likely NOT basic (check these)

| Refs | Part |
|---|---|
| L101 | 10 uH 4 A shielded, Bourns SRP7028A |
| L102 | 2.2 uH 3 A shielded, Taiyo Yuden NR40xx |
| L301 | 15 uH 0805 (SX1262 DC-DC) |
| L201, L202 | 2.0 nH and 24 nH 0603 RF inductors |
| FB301, FB401 | 600 ohm @ 100 MHz 0603 bead |
| C101, C102 | 4.7 uF 100 V X7R 1210 |
| C105-C107 | 22 uF 25 V X7R 1210 |
| C111, C112 | 22 uF 10 V 0805 |
| C419 | 1 nF 2 kV 1206 |
| C103 | 100 nF 100 V 0805 |
| C113 | 1 uF 100 V 1206 |
| R113 | 8.06k 1% 0603 (eFuse current limit) |
| R101-R109, R404 | 1% E96 values: 196k, 53.6k, 10.2k, 294k, 43.2k, 453k, 12.4k |
| R115, R116 | 0R 2512 metal-strip jumper, Vishay WSL251200000ZEA9 (rail isolation links). If JLC has no stock, a thick-film 2512 0R is rated about 2 A, which is enough for the 3.3 V rail but marginal for 5 V |
| R504, R505 | 120R 0805 (RS-485 termination, 0805 for the power) |
| R506, R507 | 390R 0603 (RS-485 bias) |
| U601, U602, U603 | 74LVC2G04GW,125 dual inverter, SOT-363 (activity LED buffers). Stock not checked yet |
| D601-D606, D203, D301, D504 | 0603 LEDs: green (D601, D603, D605, D301, D504), yellow (D602, D604, D606, D203) |
| R606-R611 | 470R 0603 |

Everything else (100 nF, 1 uF, 10 uF, 10 nF, 1 nF, 18 pF, 10 pF, 47 pF, 4.7 nF caps;
10k, 100k, 5.1k, 2.2k, 1k, 680, 330, 120, 100, 33, 0R, 1M resistors; resistors are all 0603,
capacitors 0402 or 0603) should be basic.

## LoRa RF and Ethernet line parts (all 0603)
LoRa, from the Semtech SX1262MB1CAS parts list. C0G capacitors, wire-wound inductors, tight tolerance:
47 nF, 47 pF, 39 pF (x2), 5.6 pF, 3.3 pF (x2), 3.0 pF, 2.4 pF, 1.8 pF (x2); 47 nH, 15 nH, 9.1 nH, 4.7 nH, 2.5 nH; one 0 ohm link.
Ethernet, from the WIZnet W5500 reference: 49.9 ohm 1% (x2), 82 ohm 1% (x2), 10 ohm 1%, 22 nF, 10 nF, 6.8 nF (x2).

## Not placed (NP)
The 2.4 GHz matching parts are set on the VNA: series parts 0 ohm, shunt parts NP. C308 and C321 on the LoRa sheet are NP as in the Semtech build.
