# comm-bridge: stackup and RF trace geometry

Status: first estimate, 19 Dec 2026. The ordered geometry must be taken
from the JLCPCB impedance calculator on the day of the order, because
JLC adjusts its published material values from time to time.

## Stackup

JLCPCB 4-layer, 1.6 mm, impedance-controlled, 7628 stackup (JLC04161H-7628).

| Layer | Material          | Thickness | Use                                   |
|-------|-------------------|-----------|---------------------------------------|
| L1    | Copper, 1 oz      | 0.035 mm  | Components, RF traces, signals        |
|       | Prepreg 7628 x1   | 0.2104 mm | Dk 4.4 (JLC calculator value)         |
| L2    | Copper, 0.5 oz    | 0.0175 mm | Solid ground, no splits under RF      |
|       | Core              | 1.065 mm  |                                       |
| L3    | Copper, 0.5 oz    | 0.0175 mm | Power (24 V, 3.3 V) and ground fill   |
|       | Prepreg 7628 x1   | 0.2104 mm |                                       |
| L4    | Copper, 1 oz      | 0.035 mm  | Signals, ground fill                  |

JLC has published two values for 7628 prepreg Dk: 4.4 (current
calculator and capabilities page) and 4.6 (older stackup page). Both are
carried through the calculation below.

Why 7628 and not the thinner 3313 stackup: at 0.21 mm to the reference
plane a 50 ohm trace is about 0.35 mm wide, which is close to the width
of 0402 pads and the QFN RF pin, so there is little width step at each
component. On the 3313 stackup (about 0.1 mm) the same trace is about
0.17 mm wide and a 0.02 mm etch error moves the impedance about twice
as far.

## 50 ohm microstrip on L1 over L2

Calculated with tools/impedance.py (Hammerstad-Jensen, strip thickness
included, no solder mask).

| Dk  | Width for 50 ohm | Effective Dk | Wavelength at 2.44 GHz | Quarter wave |
|-----|------------------|--------------|------------------------|--------------|
| 4.4 | 0.373 mm         | 3.33         | 67.3 mm                | 16.8 mm      |
| 4.6 | 0.360 mm         | 3.46         | 66.1 mm                | 16.5 mm      |

Solder mask over the trace lowers the impedance by roughly 1 to 2 ohm,
which moves the 50 ohm width down toward 0.35 mm. A published
measurement on this JLC stackup found 50 ohm at 0.33 mm width with
0.508 mm clearance to top-layer ground.

Design starting value: 0.35 mm, top-layer ground kept at least 0.5 mm
from the trace, via fence along both sides. Replace with the JLC
calculator result before ordering.

## Sensitivity (Dk 4.4, nominal 0.373 mm)

| Change               | Impedance |
|----------------------|-----------|
| Prepreg 0.02 mm thin | 47.1 ohm  |
| Prepreg 0.02 mm thick| 52.7 ohm  |
| Trace 0.02 mm narrow | 51.5 ohm  |
| Trace 0.02 mm wide   | 48.6 ohm  |

Prepreg thickness is the larger error source. JLC's stated impedance
tolerance is +/-10 percent, which is 45 to 55 ohm. At 2.4 GHz over a
trace of 10 to 20 mm that mismatch costs well under 0.1 dB, so the
trace is not the risk. The antenna match is.

## Grounded coplanar lines

The closed-form CPWG formula in the script is not accurate enough on
this stackup: it returns 57.7 ohm for the geometry that was measured at
50 ohm. CPWG widths will come from the JLC calculator (coplanar
single-ended type). No CPWG design values are stated here.

## Test coupon (breakaway section)

Purpose: measure what the fab delivered and compare it to the numbers
above.

- Three microstrip through lines, 50 mm long, widths 0.30, 0.35 and
  0.40 mm, SMA edge-launch at each end
- One microstrip through line, 0.35 mm, 100 mm long. With the 50 mm
  line this gives loss per unit length with connector loss removed.
- One CPWG through line, 50 mm, geometry from the JLC calculator
- One line with no solder mask, 0.35 mm, 50 mm, to measure the mask
  effect directly

Measurements: S11 and S21 from 100 MHz to 3 GHz or the VNA limit,
impedance of each width from the time-domain view if the VNA has one.

## Open items

1. JLC calculator values for microstrip and CPWG (needs the order page).
2. SMA edge-launch part number and its footprint for a 1.6 mm board.
3. Whether to order with JLC's impedance control option and test report.
