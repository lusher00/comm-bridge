"""Every number in the comm-bridge calc book is computed here.
Pure Python, no dependencies. Run directly to print the values."""
import math

C0 = 299.792458  # mm/ns  (also mm*GHz)

# ------------------------------------------------------------ microstrip
def hj_steps(w, h, er, t):
    """Hammerstad-Jensen microstrip with strip-thickness correction.
    Returns every intermediate value so the sheet can show the work."""
    dw = (t / math.pi) * math.log(1 + 4 * math.e / ((t / h) * (1 / math.tanh(math.sqrt(6.517 * w / h))) ** 2))
    dwr = 0.5 * dw * (1 + 1 / math.cosh(math.sqrt(er - 1)))
    we = w + dwr
    u = we / h
    a = 1 + (1 / 49) * math.log((u**4 + (u / 52) ** 2) / (u**4 + 0.432)) + (1 / 18.7) * math.log(1 + (u / 18.1) ** 3)
    b = 0.564 * ((er - 0.9) / (er + 3)) ** 0.053
    eeff = (er + 1) / 2 + (er - 1) / 2 * (1 + 10 / u) ** (-a * b)
    f = 6 + (2 * math.pi - 6) * math.exp(-((30.666 / u) ** 0.7528))
    z01 = 60 * math.log(f / u + math.sqrt(1 + (2 / u) ** 2))
    return dict(dw=dw, dwr=dwr, we=we, u=u, a=a, b=b, eeff=eeff, f=f, z01=z01, z0=z01 / math.sqrt(eeff))

def z0(w, h, er, t): return hj_steps(w, h, er, t)['z0']

def bisect(fn, lo, hi, n=80):
    flo = fn(lo)
    for _ in range(n):
        mid = (lo + hi) / 2
        if (fn(mid) > 0) == (flo > 0): lo = mid
        else: hi = mid
    return (lo + hi) / 2

def w_for(zt, h, er, t): return bisect(lambda w: z0(w, h, er, t) - zt, 0.05, 2.0)

def gamma(z, zref=50.0): return abs((z - zref) / (z + zref))
def rl_db(g): return -20 * math.log10(g)
def ml_db(g): return -10 * math.log10(1 - g * g)
def vswr(g): return (1 + g) / (1 - g)
def fspl(f_mhz, d_km): return 32.44 + 20 * math.log10(f_mhz) + 20 * math.log10(d_km)

V = {}
# stackup JLC04161H-7628
h, t = 0.2104, 0.035
V['h'], V['t'] = h, t
for er in (4.4, 4.6):
    w = w_for(50, h, er, t); s = hj_steps(w, h, er, t)
    lam = C0 / 2.442 / math.sqrt(s['eeff'])
    V[f'w50_{er}'] = w; V[f'ee_{er}'] = s['eeff']; V[f'lam_{er}'] = lam
w50 = V['w50_4.4']
V['hj'] = hj_steps(w50, h, 4.4, t)
V['z_035'] = z0(0.35, h, 4.4, t); V['z_033'] = z0(0.33, h, 4.4, t)
V['z_030'] = z0(0.30, h, 4.4, t); V['z_040'] = z0(0.40, h, 4.4, t)
V['sens'] = dict(h_m=z0(w50, h - 0.02, 4.4, t), h_p=z0(w50, h + 0.02, 4.4, t),
                 w_m=z0(w50 - 0.02, h, 4.4, t), w_p=z0(w50 + 0.02, h, 4.4, t),
                 er46=z0(w50, h, 4.6, t))
# differential pair first estimate (IPC-2141 edge-coupled microstrip)
sgap = 0.20
kf = 1 - 0.48 * math.exp(-0.96 * sgap / h)
V['dp'] = dict(s=sgap, k=kf, z0_90=90 / 2 / kf, z0_100=100 / 2 / kf,
               w90=w_for(90 / 2 / kf, h, 4.4, t), w100=w_for(100 / 2 / kf, h, 4.4, t))

# ------------------------------------------------------------ power
P = {}
# eFuse TPS26600
P['ilim'] = 12 / 8.06
P['slew'] = 4.7e-6 * 24.6 / 22e-9            # V/s
P['tramp'] = 24 / P['slew']
P['cin24'] = 4.7e-6 * 2 + 0.1e-6
P['iinr'] = P['cin24'] * P['slew']
# load budget
L33 = [('ESP32-S3, Wi-Fi TX peak', 340), ('W5500, 100BASE-TX', 132), ('SX1262, TX +22 dBm', 118),
       ('ADM2587E, 54 Ω load', 125), ('microSD, write', 100), ('SN65HVD230, dominant', 17),
       ('MAX3232E + misc logic', 10), ('LEDs, pull-ups', 10), ('mikroBUS / Qwiic / header', 300)]
P['L33'] = L33; P['i33'] = sum(x for _, x in L33) / 1000
P['eff3'] = 0.90; P['eff5'] = 0.88
P['p33'] = 3.3 * P['i33']; P['i5_buck3'] = P['p33'] / P['eff3'] / 5
P['i5_other'] = 0.5 + 0.02
P['i5'] = P['i5_buck3'] + P['i5_other']
P['p5'] = 5 * P['i5']; P['pin'] = P['p5'] / P['eff5']
P['iin24'] = P['pin'] / 24; P['iin15'] = P['pin'] / 15
P['pfuse'] = P['iin24'] ** 2 * 0.15; P['pfuse_lim'] = 1.5 ** 2 * 0.15
# 5 V buck TPS54360B
B = {}
B['vout'] = 0.8 * (1 + 53.6 / 10.2)
B['fsw'] = 92417 * 196 ** -0.991            # kHz
B['rt_ideal'] = 101756 * 500 ** -1.008
B['vstart'] = (1.2 / 43.2e3 - 1.2e-6) * 294e3 + 1.2
B['vstop'] = B['vstart'] - 3.4e-6 * 294e3
fs = B['fsw'] * 1e3; Lb = 10e-6
B['d24'] = B['vout'] / 24; B['d33'] = B['vout'] / 33
B['ton_min'] = B['d33'] / fs
B['dil24'] = B['vout'] * (24 - B['vout']) / (24 * Lb * fs)
B['dil33'] = B['vout'] * (33 - B['vout']) / (33 * Lb * fs)
B['iout'] = 1.5
B['ipk'] = B['iout'] + B['dil33'] / 2
B['lmin'] = (33 - B['vout']) / (3.5 * 0.3) * B['vout'] / (33 * fs)
B['cout'] = 3 * 22e-6 * 0.75
B['vrip'] = B['dil33'] / (8 * fs * B['cout'])
B['pd'] = 0.5 * B['iout'] * (1 - B['d24'])
# compensation, datasheet procedure, Iout(max) = 3.5 A
esr = 1e-3
B['fp'] = 3.5 / (2 * math.pi * B['vout'] * B['cout'])
B['fz'] = 1 / (2 * math.pi * esr * B['cout'])
B['fco1'] = math.sqrt(B['fp'] * B['fz']); B['fco2'] = math.sqrt(B['fp'] * fs / 2)
B['fco'] = min(B['fco1'], B['fco2'])
B['r4'] = (2 * math.pi * B['fco'] * B['cout'] / 12) * (B['vout'] / (0.8 * 350e-6))
B['c5'] = 1 / (2 * math.pi * B['r4'] * B['fp'])
B['c8a'] = B['cout'] * esr / B['r4']; B['c8b'] = 1 / (B['r4'] * fs * math.pi)
B['fco_fit'] = B['fco'] * 13e3 / B['r4']
B['fz_fit'] = 1 / (2 * math.pi * 13e3 * 4.7e-9)
B['fp_fit'] = 1 / (2 * math.pi * 13e3 * 47e-12)
# 3.3 V buck TLV62569
T = {}
T['vout'] = 0.6 * (1 + 453 / 100)
T['dil'] = T['vout'] * (5 - T['vout']) / (5 * 2.2e-6 * 1.5e6)
T['ipk'] = P['i33'] + T['dil'] / 2
T['vrip'] = T['dil'] / (8 * 1.5e6 * 2 * 22e-6 * 0.7)
# LEDs
LED = dict(i24=(24 - 2.0) / 10e3, p24=(24 - 2.0) ** 2 / 10e3, i5=(5 - 2.0) / 1.5e3,
           i3_yg=(3.3 - 2.0) / 680, i3_g=(3.3 - 3.0) / 680, ieth=(3.3 - 2.0) / 330)
# ------------------------------------------------------------ digital
D = {}
D['cl40'] = 24 / 2 + 3; D['cl25'] = 33 / 2 + 3
D['tau_en'] = 10e3 * 1e-6; D['t_en'] = -D['tau_en'] * math.log(1 - 0.75)
D['i2c_sink'] = 3.3 / 2.2e3
D['cb400'] = 300e-9 / (0.8473 * 2.2e3); D['cb100'] = 1000e-9 / (0.8473 * 2.2e3)
D['cc'] = {rp: 5 * 5.1 / (5.1 + rp) for rp in (56, 22, 10)}
# ------------------------------------------------------------ buses
U = {}
U['can_p_typ'] = 2.0 ** 2 / 120; U['can_p_max'] = 3.0 ** 2 / 120
U['can_len'] = (0.75 * 4000 - 2 * 150) / (2 * 5)     # m
U['vab1'] = 3.3 * 120 / (680 * 2 + 120); U['vab2'] = 3.3 * 60 / (680 * 2 + 60)
U['ibias'] = 3.3 / (680 * 2 + 120)
U['rb_need'] = (3.3 * 60 / 0.2 - 60) / 2
U['vab390'] = 3.3 * 60 / (390 * 2 + 60)
U['pt_typ'] = 2.1 ** 2 / 120; U['pt_max'] = 3.6 ** 2 / 120
# ------------------------------------------------------------ RF
R = {}
R['lam0_24'] = C0 / 2.442; R['lam0_915'] = C0 / 0.915
ee = V['ee_4.4']
R['lamg_24'] = R['lam0_24'] / math.sqrt(ee); R['lamg_915'] = R['lam0_915'] / math.sqrt(ee)
R['lamd_h3'] = C0 / 7.326 / math.sqrt(4.4)
R['g10'] = 10 ** (-10 / 20)
R['trace'] = {z: gamma(z) for z in (45, 55)}
# L-match example
ra, xa, f0 = 30.0, -20.0, 2.442e9
q = math.sqrt(50 / ra - 1)
xs = q * ra; xadd = xs - xa; xp = 50 / q
R['lm'] = dict(ra=ra, xa=xa, q=q, xs=xs, xadd=xadd, l=xadd / (2 * math.pi * f0) * 1e9,
               xp=xp, c=1 / (2 * math.pi * f0 * xp) * 1e12, g0=abs(complex(ra - 50, xa) / complex(ra + 50, xa)))
# link budgets
R['fspl915_1'] = fspl(915, 1); R['fspl24_1'] = fspl(2442, 1)
R['lora'] = {}
for sf, sens in (('SF7', -124), ('SF12', -137)):
    mpl = 22 + 2 + 2 - sens
    R['lora'][sf] = dict(sens=sens, mpl=mpl, d0=10 ** ((mpl - R['fspl915_1']) / 20),
                         d30=10 ** ((mpl - 30 - R['fspl915_1']) / 20))
R['wifi_30m'] = 20 + 2 + 2 - fspl(2442, 0.03)
R['fspl24_30m'] = fspl(2442, 0.03)
# coupon
R['td50'] = 50 * math.sqrt(ee) / C0
R['rs'] = math.sqrt(math.pi * 2.442e9 * 4e-7 * math.pi / 5.8e7)
R['ac'] = 8.686 * R['rs'] / (50 * w50 * 1e-3)
R['ad'] = 27.3 * (4.4 / (4.4 - 1)) * ((ee - 1) / math.sqrt(ee)) * 0.02 / (R['lam0_24'] * 1e-3)
R['at'] = R['ac'] + R['ad']
R['tdr3'] = C0 / math.sqrt(ee) / (2 * 3.0); R['tdr6'] = C0 / math.sqrt(ee) / (2 * 6.0)

if __name__ == '__main__':
    import pprint
    for n, d in (('V', V), ('P', P), ('B', B), ('T', T), ('LED', LED), ('D', D), ('U', U), ('R', R)):
        print('==', n); pprint.pprint(d, width=110)
