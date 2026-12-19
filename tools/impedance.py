#!/usr/bin/env python3
"""Trace impedance for the comm-bridge RF section.

Microstrip: Hammerstad-Jensen with strip-thickness correction.
Grounded coplanar waveguide (CPWG): conformal-mapping formula (Wadell),
zero-thickness conductor. On this stackup the CPWG formula reads several
ohms high at wide gaps (it gives 57.7 ohm for a geometry measured at
50 ohm), so its output is a rough guide only and is not used for design.
These are first estimates. The ordered geometry must come from the
JLCPCB impedance calculator for the stackup chosen at order time.
"""
import math
import sys
from scipy.special import ellipk
from scipy.optimize import brentq


def microstrip_z0(w, h, er, t=0.0):
    if t > 0:
        # effective width for finite strip thickness
        dw = (t / math.pi) * math.log(1 + 4 * math.e / ((t / h) * (1 / math.tanh(math.sqrt(6.517 * w / h))) ** 2))
        dwr = 0.5 * dw * (1 + 1 / math.cosh(math.sqrt(er - 1)))
        w = w + dwr
    u = w / h
    a = 1 + (1 / 49) * math.log((u**4 + (u / 52) ** 2) / (u**4 + 0.432)) + (1 / 18.7) * math.log(1 + (u / 18.1) ** 3)
    b = 0.564 * ((er - 0.9) / (er + 3)) ** 0.053
    eeff = (er + 1) / 2 + (er - 1) / 2 * (1 + 10 / u) ** (-a * b)
    f = 6 + (2 * math.pi - 6) * math.exp(-((30.666 / u) ** 0.7528))
    z01 = 60 * math.log(f / u + math.sqrt(1 + (2 / u) ** 2))
    return z01 / math.sqrt(eeff), eeff


def cpwg_z0(w, g, h, er):
    a = w
    b = w + 2 * g
    k = a / b
    kp = math.sqrt(1 - k * k)
    k1 = math.tanh(math.pi * a / (4 * h)) / math.tanh(math.pi * b / (4 * h))
    k1p = math.sqrt(1 - k1 * k1)
    # scipy ellipk takes m = k^2
    r = ellipk(k * k) / ellipk(kp * kp)
    r1 = ellipk(k1 * k1) / ellipk(k1p * k1p)
    eeff = (1 + er * r1 / r) / (1 + r1 / r)
    z0 = 60 * math.pi / math.sqrt(eeff) / (r + r1)
    return z0, eeff


def solve(fn, target, lo=0.05, hi=2.0):
    return brentq(lambda w: fn(w) - target, lo, hi)


if __name__ == "__main__":
    h = 0.2104   # mm, L1 to L2, one sheet of 7628 (JLC04161H-7628)
    t = 0.035    # mm, 1 oz outer copper
    f = 2.44e9   # Hz, centre of the 2.4 GHz band
    print(f"h = {h} mm, t = {t} mm")
    for er in (4.4, 4.6):
        w = solve(lambda x: microstrip_z0(x, h, er, t)[0], 50)
        z, ee = microstrip_z0(w, h, er, t)
        lam = 299.792458 / (f / 1e9) / math.sqrt(ee)  # mm
        print(f"er={er}: 50 ohm microstrip w = {w:.3f} mm, eeff = {ee:.2f}, wavelength at 2.44 GHz = {lam:.1f} mm, quarter = {lam/4:.1f} mm")
        for g in (0.2, 0.3, 0.508):
            wc = solve(lambda x: cpwg_z0(x, g, h, er)[0], 50)
            print(f"         50 ohm CPWG gap {g} mm: w = {wc:.3f} mm (zero-thickness model)")
    # sensitivity of the microstrip to fab tolerance
    er = 4.4
    w = solve(lambda x: microstrip_z0(x, h, er, t)[0], 50)
    print("sensitivity at er=4.4, nominal w = %.3f mm:" % w)
    for dh in (-0.02, 0.02):
        print(f"  h {dh:+.2f} mm -> {microstrip_z0(w, h+dh, er, t)[0]:.1f} ohm")
    for dw in (-0.02, 0.02):
        print(f"  w {dw:+.2f} mm -> {microstrip_z0(w+dw, h, er, t)[0]:.1f} ohm")
    # check against a published JLC7628 measurement: CPWG 0.33 mm trace, 0.508 mm gap measured 50 ohm
    print("check: CPWG w=0.33 g=0.508 er=4.4 -> %.1f ohm (zero-thickness)" % cpwg_z0(0.33, 0.508, h, 4.4)[0])
    print("check: microstrip w=0.33 er=4.4 -> %.1f ohm" % microstrip_z0(0.33, h, 4.4, t)[0])
