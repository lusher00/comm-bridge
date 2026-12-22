"""comm-bridge rev A - schematic description.
Run: python3 design.py <outdir>

Generated draft. Parts with the value NP are not placed by the assembler.
RF matching values are starting points to confirm by measurement.
Once the schematic is edited by hand in KiCad, stop regenerating it."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kgen import *

L_ = 'comm-bridge'
FPDIR = '/usr/share/kicad/footprints'

# ---------------------------------------------------------------- footprints
R0402 = 'Resistor_SMD:R_0402_1005Metric'
R0603 = 'Resistor_SMD:R_0603_1608Metric'
C0402 = 'Capacitor_SMD:C_0402_1005Metric'
C0603 = 'Capacitor_SMD:C_0603_1608Metric'
C0805 = 'Capacitor_SMD:C_0805_2012Metric'
C1210 = 'Capacitor_SMD:C_1210_3225Metric'
L0402 = 'Inductor_SMD:L_0402_1005Metric'
L0603 = 'Inductor_SMD:L_0603_1608Metric'
L0805 = 'Inductor_SMD:L_0805_2012Metric'
LED0603 = 'LED_SMD:LED_0603_1608Metric'
MSTBA = 'Connector_Phoenix_MSTB:PhoenixContact_MSTBA_2,5_{n}-G-5,08_1x{n:02d}_P5.08mm_Horizontal'
MC35 = 'Connector_Phoenix_MC:PhoenixContact_MC_1,5_{n}-G-3.5_1x{n:02d}_P3.50mm_Horizontal'
SWPB = 'Button_Switch_SMD:SW_SPST_TL3342'
TP5015 = 'TestPoint:TestPoint_Keystone_5015_Micro-Minature'
TP5019 = 'TestPoint:TestPoint_Keystone_5019_Minature'
R0805 = 'Resistor_SMD:R_0805_2012Metric'
R2512 = 'Resistor_SMD:R_2512_6332Metric'
PAD15 = 'TestPoint:TestPoint_Pad_D1.5mm'
SMA = 'Connector_Coaxial:SMA_Amphenol_132289_EdgeMount'
SJ = 'Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm'
SJB = 'Jumper:SolderJumper-2_P1.3mm_Bridged_RoundedPad1.0x1.5mm'
XTAL3225 = 'Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm'

def R(ref, val, a, b, fp=R0603, **k): return Part(ref, 'Device:R', val, fp, {'1': a, '2': b}, **k)
def C(ref, val, a, b, fp=C0603, **k): return Part(ref, 'Device:C', val, fp, {'1': a, '2': b}, **k)
def Lx(ref, val, a, b, fp=L0603, **k): return Part(ref, 'Device:L', val, fp, {'1': a, '2': b}, **k)
def FB(ref, val, a, b, fp=L0603, **k): return Part(ref, 'Device:FerriteBead_Small', val, fp, {'1': a, '2': b}, **k)
def LED(ref, col, k_, a): return Part(ref, 'Device:LED', col, LED0603, {'1': k_, '2': a})
def BTN(ref, val, a, b): return Part(ref, 'Switch:SW_Push', val, SWPB, {'1': a, '2': b})
def TP(ref, net, fp=TP5015, val=None, **k): return Part(ref, 'Connector:TestPoint', val or net, fp, {'1': net}, **k)
def JP(ref, val, a, b, bridged=False):
    return Part(ref, 'Jumper:SolderJumper_2_Bridged' if bridged else 'Jumper:SolderJumper_2_Open', val,
                SJB if bridged else SJ, {'1': a, '2': b})
def TERM(ref, val, n, nets, fp=MSTBA):
    return Part(ref, f'Connector:Screw_Terminal_01x{n:02d}', val, fp.format(n=n), {str(i + 1): x for i, x in enumerate(nets)})

# ---------------------------------------------------------------- custom symbols
custom = dict([
    make_ic(f'{L_}:PE4259', [('5', 'RFC', 'bidirectional'), None, ('4', 'CTRL', 'input'), ('6', 'VDD', 'power_in')],
            [('1', 'RF1', 'bidirectional'), ('3', 'RF2', 'bidirectional'), None, ('2', 'GND', 'power_in')],
            footprint='Package_TO_SOT_SMD:SOT-363_SC-70-6', desc='SPDT RF switch, single-pin control (pin 6 = VDD)'),
    make_ic(f'{L_}:TPS26600PWP',
            [('1', 'IN', 'power_in'), ('2', 'IN', 'power_in'), None, ('3', 'UVLO', 'input'), ('5', 'OVP', 'input'),
             ('6', 'MODE', 'input'), ('7', '~{SHDN}', 'input'), ('8', 'RTN', 'passive'), ('17', 'RTN', 'passive')],
            [('16', 'OUT', 'power_out'), ('15', 'OUT', 'passive'), None, ('14', '~{FLT}', 'open_collector'), ('10', 'IMON', 'output'),
             ('11', 'ILIM', 'passive'), ('12', 'dVdT', 'passive'), None, ('9', 'GND', 'power_in')],
            footprint='Package_SO:HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm',
            desc='60 V 2 A eFuse with reverse polarity protection. Pins 4 and 13 are NC. Pad 17 = RTN'),
    make_ic(f'{L_}:74LVC2G04', [('5', 'VCC', 'power_in'), None, ('1', '1A', 'input'), None, None, None, None, ('3', '2A', 'input')],
            [None, None, ('6', '1Y', 'output'), None, None, None, None, ('4', '2Y', 'output'), None, ('2', 'GND', 'power_in')],
            footprint='Package_TO_SOT_SMD:SOT-363_SC-70-6', desc='Dual inverter'),
    make_ic(f'{L_}:TCXO_4P', [('4', 'VCC', 'power_in'), ('1', 'NC', 'no_connect'), ('2', 'GND', 'power_in')],
            [('3', 'OUT', 'output')], ref='Y',
            footprint='Oscillator:Oscillator_SMD_Abracon_ASE-4Pin_3.2x2.5mm', desc='32 MHz clipped-sine TCXO'),
])

proj = Project('comm-bridge', 'A-draft2', custom)

# ================================================================== POWER
pw = Sheet('Power', 'power.kicad_sch', 'Power: 24 V input, 5 V and 3.3 V rails')
pw.group('24 V input: eFuse and surge clamp', [
    TERM('J101', '24V IN', 2, ['VIN_RAW', 'GND']),
    Part('D102', 'Device:D_TVS', 'SMBJ33CA', 'Diode_SMD:D_SMB', {'1': 'VIN_RAW', '2': 'GND'},
         note='Bidirectional so a reversed supply does not conduct. Clamp 53 V, inside the eFuse +/-60 V rating'),
    C('C113', '1uF 100V', 'VIN_RAW', 'GND', fp='Capacitor_SMD:C_1206_3216Metric'),
    Part('U103', f'{L_}:TPS26600PWP', 'TPS26600PWPR', 'Package_SO:HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm',
         {'1': 'VIN_RAW', '2': 'VIN_RAW', '3': 'EFUSE_RTN', '5': 'EFUSE_RTN', '6': 'EFUSE_MODE', '7': 'NC', '8': 'EFUSE_RTN',
          '17': 'EFUSE_RTN', '16': '+24V', '15': '+24V', '14': 'NC', '10': 'NC', '11': 'EFUSE_ILIM', '12': 'EFUSE_DVDT',
          '9': 'GND'}, mpn='TPS26600PWPR',
         note='LCSC C544399. UVLO and OVP tied to RTN select the internal 15 V / 33 V thresholds. SHDN has an internal pull-up. RTN must not connect to GND'),
    R('R113', '8.06k 1%', 'EFUSE_ILIM', 'EFUSE_RTN', note='Current limit = 12 / R(k) = 1.5 A'),
    C('C114', '22nF', 'EFUSE_DVDT', 'EFUSE_RTN', note='Output ramp about 5 ms'),
    R('R114', '0R NP', 'EFUSE_MODE', 'EFUSE_RTN', dnp=True, note='Open = circuit breaker with auto-retry. Fitted = current limiting with auto-retry'),
    Part('D101', 'Device:D_Schottky', 'B360A', 'Diode_SMD:D_SMA', {'2': 'GND', '1': '+24V'}, note='Clamps negative spikes at the eFuse output when it opens'),
    C('C101', '4.7uF 100V X7R', '+24V', 'GND', fp=C1210), C('C102', '4.7uF 100V X7R', '+24V', 'GND', fp=C1210),
    C('C103', '100nF 100V', '+24V', 'GND', fp=C0805),
    R('R110', '10k', '+24V', 'LED24_A'), LED('D104', 'green 24V', 'GND', 'LED24_A'),
    TP('TP101', '+24V', TP5019),
], note='24 V nominal industrial supply.')

pw.group('5 V buck: TPS54360 (60 V, 3.5 A), 500 kHz', [
    Part('U101', 'Regulator_Switching:TPS54360DDA', 'TPS54360BDDAR', 'Package_SO:TI_SO-PowerPAD-8_ThermalVias',
         {'1': 'BUCK5_BOOT', '2': '+24V', '3': 'BUCK5_EN', '4': 'BUCK5_RT', '5': 'BUCK5_FB', '6': 'BUCK5_COMP',
          '7': 'GND', '8': 'BUCK5_SW', '9': 'GND'}),
    C('C104', '100nF 50V', 'BUCK5_BOOT', 'BUCK5_SW'),
    Part('D103', 'Device:D_Schottky', 'B560C', 'Diode_SMD:D_SMC', {'1': 'BUCK5_SW', '2': 'GND'}, note='Catch diode, 60 V 5 A'),
    Lx('L101', '10uH 4A shielded', 'BUCK5_SW', '+5V_BUCK', fp='Inductor_SMD:L_Bourns_SRP7028A_7.3x6.6mm'),
    C('C105', '22uF 25V X7R', '+5V_BUCK', 'GND', fp=C1210), C('C106', '22uF 25V X7R', '+5V_BUCK', 'GND', fp=C1210),
    C('C107', '22uF 25V X7R', '+5V_BUCK', 'GND', fp=C1210),
    R('R101', '196k 1%', 'BUCK5_RT', 'GND', note='500 kHz'),
    R('R102', '53.6k 1%', '+5V_BUCK', 'BUCK5_FB'), R('R103', '10.2k 1%', 'BUCK5_FB', 'GND'),
    R('R104', '13k', 'BUCK5_COMP', 'BUCK5_CZ'), C('C108', '4.7nF', 'BUCK5_CZ', 'GND'), C('C109', '47pF', 'BUCK5_COMP', 'GND'),
    R('R105', '294k 1%', '+24V', 'BUCK5_EN'), R('R106', '43.2k 1%', 'BUCK5_EN', 'GND'),
    R('R111', '1.5k', '+5V', 'LED5_A'), LED('D105', 'green 5V', 'GND', 'LED5_A'),
    R('R115', '0R 2512', '+5V_BUCK', '+5V', fp=R2512, mpn='Vishay WSL251200000ZEA9',
      note='Rail isolation link. Lift to split the buck from the rail, or fit a shunt to measure rail current.'),
    TP('TP102', '+5V', note='Load side of R115: bench injection'),
], note='FB 0.8 V -> 5.0 V. UVLO on at about 9 V, off at about 8 V. CHECK: compensation R104/C108/C109 against the TPS54360B datasheet design example.')

pw.group('3.3 V buck: TLV62569 (2 A), 1.5 MHz', [
    Part('U102', 'Regulator_Switching:TLV62569DBV', 'TLV62569DBVR', 'Package_TO_SOT_SMD:SOT-23-5',
         {'1': 'BUCK3_EN', '2': 'GND', '3': 'BUCK3_SW', '4': '+5V', '5': 'BUCK3_FB'}),
    R('R107', '100k', '+5V', 'BUCK3_EN'),
    C('C110', '10uF 16V', '+5V', 'GND', fp=C0805),
    Lx('L102', '2.2uH 3A shielded', 'BUCK3_SW', '+3V3_BUCK', fp='Inductor_SMD:L_Taiyo-Yuden_NR-40xx'),
    C('C111', '22uF 10V', '+3V3_BUCK', 'GND', fp=C0805), C('C112', '22uF 10V', '+3V3_BUCK', 'GND', fp=C0805),
    R('R108', '453k 1%', '+3V3_BUCK', 'BUCK3_FB'), R('R109', '100k 1%', 'BUCK3_FB', 'GND'),
    R('R112', '680', '+3V3', 'LED3_A'), LED('D106', 'green 3V3', 'GND', 'LED3_A'),
    R('R116', '0R 2512', '+3V3_BUCK', '+3V3', fp=R2512, mpn='Vishay WSL251200000ZEA9',
      note='Rail isolation link. Lift to split the buck from the rail, or fit a shunt to measure rail current.'),
    TP('TP103', '+3V3', note='Load side of R116: bench injection'),
], note='FB 0.6 V -> 3.32 V.')

pw.group('Ground test points (one per corner) and mounting holes', [
    TP('TP104', 'GND', TP5019), TP('TP105', 'GND', TP5019), TP('TP106', 'GND', TP5019), TP('TP107', 'GND', TP5019),
] + [Part(f'H{i}', 'Mechanical:MountingHole', 'M3 board' if i <= 4 else 'M3 lid', 'MountingHole:MountingHole_3.2mm_M3', {}) for i in range(1, 9)],
    note='H1-H4 mount the board. H5-H8 are a separate set for an enclosure lid.')

# ================================================================== MCU + 2.4 GHz
mc = Sheet('MCU', 'mcu.kicad_sch', 'ESP32-S3FN8, 2.4 GHz RF, status LED')
mc.group('ESP32-S3FN8 (8 MB flash in package)', [
    Part('U201', 'MCU_Espressif:ESP32-S3', 'ESP32-S3FN8', 'Package_DFN_QFN:QFN-56-1EP_7x7mm_P0.4mm_EP4x4mm', {
        '1': 'RF_CHIP', '2': 'VDD3P3_RF', '4': 'EN', '5': 'BOOT',
        '6': 'MB_AN', '7': 'MB_PWM', '8': 'GPIO3_SPARE', '9': 'MB_INT', '10': 'MB_RST', '11': 'MB_CS',
        '12': 'EXP_SCK', '13': 'EXP_MOSI', '14': 'EXP_MISO', '15': 'EXP_CS2',
        '16': 'SPI_MOSI', '17': 'SPI_SCK', '18': 'SPI_MISO', '19': 'ETH_CS',
        '20': '+3V3', '21': 'ETH_INT', '22': 'SD_CS', '23': 'I2C_SDA', '24': 'I2C_SCL',
        '25': 'USB_DN', '26': 'USB_DP', '27': 'LED_DIN', '28': 'EXP_IO', '29': 'VDD_SPI',
        '30': 'NC', '31': 'NC', '32': 'NC', '33': 'NC', '34': 'NC', '35': 'NC',
        '36': 'LED2_IO48', '37': 'MB_RX', '38': 'LORA_NSS', '39': 'LORA_BUSY', '40': 'LORA_DIO1', '41': 'LORA_NRST',
        '42': 'CAN_TX', '43': 'CAN_RX', '44': 'RS485_TX', '45': 'RS485_RX', '46': '+3V3', '47': 'RS485_DE',
        '48': 'MB_TX', '49': 'RS232_TX', '50': 'RS232_RX', '51': 'GPIO45_SPARE', '52': 'GPIO46_SPARE',
        '53': 'XTAL_N', '54': 'XTAL_P', '55': '+3V3', '57': 'GND'},
        note='Pins 30-35 go to the in-package flash and stay unconnected'),
    Lx('L201', '2.0nH', '+3V3', 'VDD3P3_RF'), C('C201', '10uF', 'VDD3P3_RF', 'GND', fp=C0603),
    C('C202', '100nF', 'VDD3P3_RF', 'GND', fp=C0402),
    C('C203', '100nF', '+3V3', 'GND', fp=C0402), C('C204', '1uF', '+3V3', 'GND', fp=C0402),
    C('C205', '100nF', '+3V3', 'GND', fp=C0402), C('C206', '100nF', '+3V3', 'GND', fp=C0402),
    C('C207', '1uF', 'VDD_SPI', 'GND', fp=C0402), C('C208', '100nF', 'VDD_SPI', 'GND', fp=C0402),
    C('C209', '10uF', '+3V3', 'GND', fp=C0603),
    R('R201', '10k', '+3V3', 'EN'), C('C210', '1uF', 'EN', 'GND', fp=C0603), BTN('SW201', 'RESET', 'EN', 'GND'),
    R('R202', '10k', '+3V3', 'BOOT'), BTN('SW202', 'BOOT', 'BOOT', 'GND'),
    R('R205', '2.2k', '+3V3', 'I2C_SDA'), R('R206', '2.2k', '+3V3', 'I2C_SCL'),
], note='GPIO map is in docs/pinmap.md. Strapping pins GPIO3, GPIO45, GPIO46 are left on test pads only. CHECK: supply filter and decoupling against the Espressif ESP32-S3 reference schematic.')

mc.group('40 MHz crystal', [
    Part('Y201', 'Device:Crystal_GND24', '40MHz 10ppm CL15', XTAL3225, mpn='X322540MPB4SI', nets= {'1': 'XTAL_P_X', '2': 'GND', '3': 'XTAL_N', '4': 'GND'}),
    Lx('L202', '24nH', 'XTAL_P', 'XTAL_P_X', note='Series part on XTAL_P per Espressif; final value by test'),
    C('C211', '24pF', 'XTAL_P_X', 'GND', fp=C0603), C('C212', '24pF', 'XTAL_N', 'GND', fp=C0603),
], note='Y201 = YXC X322540MPB4SI (LCSC C9010), CL 15 pF: C = 2 x (CL - 3 pF stray) = 24 pF. Tune by measuring frequency error.')

mc.group('2.4 GHz RF: chip match, path selector, antenna match, PCB antenna', [
    C('C213', 'NP', 'RF_CHIP', 'GND', fp=C0603, dnp=True),
    Lx('L203', '0R', 'RF_CHIP', 'RF_50'),
    C('C214', 'NP', 'RF_50', 'GND', fp=C0603, dnp=True),
    R('R203', '0R', 'RF_50', 'RF_ANT_M', note='Fit for antenna'),
    R('R204', '0R', 'RF_50', 'RF_TEST', dnp=True, note='Fit instead of R203 for conducted test. Shares the RF_50 pad with R203'),
    Part('J201', 'Connector:Conn_Coaxial', 'U.FL', 'Connector_Coaxial:U.FL_Hirose_U.FL-R-SMT-1_Vertical', {'1': 'RF_TEST', '2': 'GND'}),
    C('C215', 'NP', 'RF_ANT_M', 'GND', fp=C0603, dnp=True),
    Lx('L204', '0R', 'RF_ANT_M', 'RF_FEED'),
    C('C216', 'NP', 'RF_FEED', 'GND', fp=C0603, dnp=True),
    Part('D201', 'Device:D_TVS', 'ESD 0.2pF NP', 'Diode_SMD:D_0603_1608Metric', {'1': 'RF_FEED', '2': 'GND'}, dnp=True),
    Part('AE201', 'Device:Antenna_Shield', 'IFA 2.4GHz', 'RF_Antenna:Texas_SWRA117D_2.4GHz_Right', {'1': 'RF_FEED', '2': 'GND'},
         note='TI SWRA117D inverted-F. No copper on any layer under it'),
], note='All RF traces 50 ohm microstrip on L1 over solid L2 ground. Matching parts are 0603 so they can be changed by hand during VNA tuning. Start: series parts 0R, shunt parts not fitted.')

mc.group('Status LED (addressable RGB, 5 V with level shift)', [
    Part('U202', '74xGxx:74AHCT1G125', '74AHCT1G125', 'Package_TO_SOT_SMD:SOT-23-5',
         {'1': 'GND', '2': 'LED_DIN', '3': 'GND', '4': 'LED_DIN_5V', '5': '+5V'}),
    C('C217', '100nF', '+5V', 'GND', fp=C0402),
    Part('D202', 'LED:WS2812B-2020', 'WS2812B-2020', 'LED_SMD:LED_WS2812B-2020_PLCC4_2.0x2.0mm',
         {'1': 'NC', '2': 'GND', '3': 'LED_DIN_5V', '4': '+5V'}),
    C('C218', '100nF', '+5V', 'GND', fp=C0402),
    R('R207', '1k', 'LED2_IO48', 'LED2_A', note='About 1.3 mA'),
    LED('D203', 'yellow', 'GND', 'LED2_A'),
])

mc.group('Spare and strapping pins on pads', [
    TP('TP201', 'GPIO3_SPARE', PAD15), TP('TP202', 'GPIO45_SPARE', PAD15), TP('TP203', 'GPIO46_SPARE', PAD15),
    TP('TP204', 'EN'), TP('TP205', 'SPI_SCK'), TP('TP206', 'EXP_SCK'),
])

# ================================================================== LoRa
lo = Sheet('LoRa', 'lora.kicad_sch', 'SX1262 915 MHz')
lo.group('SX1262 with TCXO and DC-DC', [
    Part('U301', 'RF:SX1262IMLTRT', 'SX1262IMLTRT', 'Package_DFN_QFN:QFN-24-1EP_4x4mm_P0.5mm_EP2.6x2.6mm', {
        '1': '+3V3_LORA', '2': 'GND', '3': 'LORA_XTA', '4': 'NC', '6': 'NC', '7': 'LORA_VREG',
        '9': 'LORA_DCC', '10': '+3V3_LORA', '11': '+3V3_LORA', '12': 'LORA_TXEN', '13': 'LORA_DIO1',
        '14': 'LORA_BUSY', '15': 'LORA_NRST', '16': 'SPI_MISO', '17': 'SPI_MOSI', '18': 'SPI_SCK', '19': 'LORA_NSS',
        '21': 'LORA_RFI_P', '22': 'LORA_RFI_N', '23': 'LORA_RFO', '24': 'LORA_VR_PA'},
        note='SX1262: VDD_IN ties to VBAT. DIO2 drives the RF switch. DIO3 unused: the TCXO is always powered'),
    FB('FB301', '600R@100MHz', '+3V3', '+3V3_LORA'),
    R('R306', '680', '+3V3_LORA', 'LEDLORA_A'), LED('D301', 'green', 'GND', 'LEDLORA_A'),
    C('C301', '10uF', '+3V3_LORA', 'GND', fp=C0603), C('C302', '100nF', '+3V3_LORA', 'GND', fp=C0402),
    C('C303', '100nF', '+3V3_LORA', 'GND', fp=C0402),
    Lx('L301', '15uH', 'LORA_DCC', 'LORA_VREG', fp=L0805), C('C304', '470nF', 'LORA_VREG', 'GND', fp=C0402),
    Part('Y301', f'{L_}:TCXO_4P', '32MHz TCXO 3V3', 'Oscillator:Oscillator_SMD_Abracon_ASE-4Pin_3.2x2.5mm',
         {'1': 'NC', '2': 'GND', '3': 'LORA_TCXO_OUT', '4': 'LORA_TCXO_V'}, mpn='OW2EL89CENUXFMYLC-32M', note='YXC, LCSC C22434888. Pinout 1 NC, 2 GND, 3 OUT, 4 VDD (datasheet p2)'),
    R('R305', '10', '+3V3_LORA', 'LORA_TCXO_V'),
    C('C305', '100nF', 'LORA_TCXO_V', 'GND', fp=C0402),
    R('R301', '220', 'LORA_TCXO_OUT', 'LORA_TCXO_R'), C('C306', '10pF', 'LORA_TCXO_R', 'LORA_XTA', fp=C0603),
    R('R302', '10k', '+3V3', 'LORA_NSS'),
], note='3.3 V TCXO, always on, fed from the LoRa rail through R305/C305. Output to XTA through 220 ohm and 10 pF. XTB open. Firmware: do not enable DIO3 TCXO control.')

lo.group('Transmit path: PA supply, match and harmonic filter', [
    C('C307', '47nF', 'LORA_VR_PA', 'GND', fp=C0603, note='Semtech C1'),
    C('C319', '47pF', 'LORA_VR_PA', 'GND', fp=C0603, note='Semtech C2'),
    Lx('L302', '47nH', 'LORA_VR_PA', 'LTX1', note='Semtech L1, PA supply feed'),
    Lx('L303', '0R', 'LORA_RFO', 'LTX1', note='Semtech L2'),
    C('C308', 'NP', 'LTX1', 'GND', fp=C0603, dnp=True, note='Semtech C3'),
    Lx('L304', '2.5nH', 'LTX1', 'LTX2', note='Semtech L3'),
    C('C320', '3.0pF', 'LTX1', 'LTX2', fp=C0603, note='Semtech C4, second-harmonic notch across L3'),
    C('C309', '5.6pF', 'LTX2', 'GND', fp=C0603, note='Semtech C5'),
    C('C311', '39pF', 'LTX2', 'LTX3', fp=C0603, note='Semtech C6, DC block'),
    Lx('L305', '4.7nH', 'LTX3', 'LORA_SW_TX', note='Semtech L4'),
    C('C310', '1.8pF', 'LORA_SW_TX', 'GND', fp=C0603, note='Semtech C7'),
], note='Circuit copied part for part from the Semtech SX1262 application schematic (datasheet fig. 14-2, reference design PCB_E428V03A). Values from the Semtech SX1262MB1CAS 915 MHz parts list (BOM V1a). Semtech fits 0402 parts; these are 0603, so confirm the match on the VNA. L303 is a 0 ohm link and C308 is not placed, as in the Semtech build.')

lo.group('Receive path: match and balun', [
    C('C321', 'NP', 'LORA_SW_RX', 'GND', fp=C0603, dnp=True, note='Semtech C13 (optional)'),
    C('C312', '2.4pF', 'LORA_SW_RX', 'LORA_RFI_P', fp=C0603, note='Semtech C11'),
    Lx('L308', '15nH', 'LORA_RFI_P', 'LORA_RFI_N', note='Semtech L6'),
    C('C313', '1.8pF', 'LORA_RFI_N', 'GND', fp=C0603, note='Semtech C12'),
], note='Values from the Semtech parts list. C321 is not placed, as in the Semtech build.')

lo.group('RF switch and antenna port', [
    Part('U302', f'{L_}:PE4259', 'PE4259', 'Package_TO_SOT_SMD:SOT-363_SC-70-6',
         {'1': 'LORA_SW_TX', '2': 'GND', '3': 'LORA_SW_RX', '4': 'LORA_SW_CTRL', '5': 'LORA_SW_ANT', '6': 'LORA_SW_VDD'},
         note='Wired as the Semtech reference: RF1 is transmit, RF2 is receive, DIO2 drives CTRL (pin 4). Pin 6 is held high here where Semtech uses a GPIO'),
    R('R303', '100', 'LORA_TXEN', 'LORA_SW_CTRL'), C('C314', '1nF', 'LORA_SW_CTRL', 'GND', fp=C0603),
    R('R304', '100', '+3V3_LORA', 'LORA_SW_VDD'), C('C315', '1nF', 'LORA_SW_VDD', 'GND', fp=C0603),
    C('C316', '39pF', 'LORA_SW_ANT', 'LANT1', fp=C0603, note='Semtech C8, DC block'),
    C('C317', '3.3pF', 'LANT1', 'GND', fp=C0603, note='Semtech C9'),
    Lx('L309', '9.1nH', 'LANT1', 'LORA_ANT', note='Semtech L5'),
    C('C318', '3.3pF', 'LORA_ANT', 'GND', fp=C0603, note='Semtech C10'),
    Part('J301', 'Connector:Conn_Coaxial', 'SMA 915MHz', SMA, {'1': 'LORA_ANT', '2': 'GND'}),
])

# ================================================================== USB, Ethernet, microSD
et = Sheet('Network', 'network.kicad_sch', 'USB, Ethernet (W5500), microSD')
et.group('USB-C (device)', [
    Part('J401', 'Connector:USB_C_Receptacle_USB2.0_16P', 'USB-C', 'Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12',
         {'A1': 'GND', 'A4': 'VBUS', 'A5': 'USB_CC1', 'A6': 'USB_DP_C', 'A7': 'USB_DN_C', 'A8': 'NC',
          'B5': 'USB_CC2', 'B6': 'USB_DP_C', 'B7': 'USB_DN_C', 'B8': 'NC', 'S1': 'USB_SHIELD'}),
    R('R401', '5.1k', 'USB_CC1', 'GND'), R('R402', '5.1k', 'USB_CC2', 'GND'),
    R('R403', '1M', 'USB_SHIELD', 'GND'), C('C401', '4.7nF 100V', 'USB_SHIELD', 'GND'),
    Part('U401', 'Power_Protection:USBLC6-2SC6', 'USBLC6-2SC6', 'Package_TO_SOT_SMD:SOT-23-6',
         {'1': 'USB_DP_C', '6': 'USB_DP', '3': 'USB_DN_C', '4': 'USB_DN', '2': 'GND', '5': 'VBUS'}),
    C('C402', '100nF', 'VBUS', 'GND'),
    TP('TP401', 'VBUS', PAD15),
], note='VBUS does not power the board. USB D+/D- routed as a 90 ohm pair.')

et.group('Ethernet: W5500', [
    Part('U402', 'Interface_Ethernet:W5500', 'W5500', 'Package_QFP:LQFP-48_7x7mm_P0.5mm', {
        '1': 'ETH_TXN', '2': 'ETH_TXP', '3': 'GND', '4': 'ETH_AVDD', '5': 'ETH_RXN', '6': 'ETH_RXP',
        '10': 'ETH_EXRES', '18': 'NC', '20': 'ETH_TOCAP', '22': 'ETH_1V2', '23': 'GND',
        '24': 'NC', '25': 'ETH_LINKLED', '26': 'NC', '27': 'ETH_ACTLED', '28': '+3V3', '29': 'GND',
        '30': 'ETH_XI', '31': 'ETH_XO', '32': 'ETH_CS', '33': 'SPI_SCK', '34': 'SPI_MISO', '35': 'SPI_MOSI',
        '36': 'ETH_INT', '37': 'EN', '38': 'GND', '39': 'GND', '40': 'GND', '41': 'GND', '42': 'GND',
        '43': 'ETH_PMODE2', '44': 'ETH_PMODE1', '45': 'ETH_PMODE0'},
        note='Reset tied to the system EN net'),
    FB('FB401', '600R@100MHz', '+3V3', 'ETH_AVDD'),
    C('C403', '10uF', 'ETH_AVDD', 'GND', fp=C0603),
    C('C404', '100nF', 'ETH_AVDD', 'GND', fp=C0402), C('C405', '100nF', 'ETH_AVDD', 'GND', fp=C0402),
    C('C406', '100nF', 'ETH_AVDD', 'GND', fp=C0402), C('C407', '100nF', 'ETH_AVDD', 'GND', fp=C0402),
    C('C408', '100nF', 'ETH_AVDD', 'GND', fp=C0402), C('C409', '100nF', '+3V3', 'GND', fp=C0402),
    R('R404', '12.4k 1%', 'ETH_EXRES', 'GND'),
    C('C410', '4.7uF', 'ETH_TOCAP', 'GND', fp=C0603), C('C411', '10nF', 'ETH_1V2', 'GND', fp=C0402),
    R('R405', '10k', '+3V3', 'ETH_PMODE2'), R('R406', '10k', '+3V3', 'ETH_PMODE1'),
    R('R407', '10k', '+3V3', 'ETH_PMODE0'),
    R('R408', '10k', '+3V3', 'ETH_CS'), R('R409', '10k', '+3V3', 'ETH_INT'),
    Part('Y401', 'Device:Crystal_GND24', '25MHz CL20', XTAL3225, mpn='X322525MOB4SI', nets={'1': 'ETH_XI', '2': 'GND', '3': 'ETH_XO', '4': 'GND'}),
    R('R410', '1M', 'ETH_XI', 'ETH_XO'),
    C('C412', '33pF', 'ETH_XI', 'GND', fp=C0603), C('C413', '33pF', 'ETH_XO', 'GND', fp=C0603),
], note='PMODE all high = auto-negotiation. CHECK every value here against the WIZnet W5500 reference schematic.')

et.group('Ethernet: line network and jack', [
    R('R411', '49.9 1%', 'ETH_TXP', 'ETH_AVDD'), R('R412', '49.9 1%', 'ETH_TXN', 'ETH_AVDD'),
    R('R413', '10 1%', 'ETH_AVDD', 'ETH_TCT'), C('C414', '22nF', 'ETH_TCT', 'GND', fp=C0603),
    C('C415', '6.8nF', 'ETH_RXP', 'ETH_RXP_J', fp=C0603), C('C416', '6.8nF', 'ETH_RXN', 'ETH_RXN_J', fp=C0603),
    R('R414', '82 1%', 'ETH_RXP', 'ETH_RCT'), R('R415', '82 1%', 'ETH_RXN', 'ETH_RCT'),
    C('C417', '10nF', 'ETH_RCT', 'GND', fp=C0603),
    Part('J403', 'Connector:RJ45_Hanrun_HR911105A_Horizontal', 'HR911105A', 'Connector_RJ:RJ45_Hanrun_HR911105A_Horizontal',
         {'1': 'ETH_TXP', '2': 'ETH_TXN', '3': 'ETH_RXP_J', '4': 'ETH_TCT', '5': 'ETH_RCT', '6': 'ETH_RXN_J',
          '8': 'ETH_CHASSIS', '9': 'ETH_LEDG_A', '10': 'ETH_LINKLED', '11': 'ETH_ACTLED', '12': 'ETH_LEDY_A', 'SH': 'ETH_CHASSIS'},
         note='CHECK LED pin order (9/10 green, 11/12 yellow) against the HR911105A datasheet'),
    R('R417', '330', '+3V3', 'ETH_LEDG_A'), R('R418', '330', '+3V3', 'ETH_LEDY_A'),
    R('R419', '1M', 'ETH_CHASSIS', 'GND'), C('C419', '1nF 2kV', 'ETH_CHASSIS', 'GND', fp='Capacitor_SMD:C_1206_3216Metric'),
], note='Line network copied from the WIZnet W5500 reference schematic (external magnetics, v1.1): 49.9 ohm from TXP and TXN to the analog rail, TX centre tap fed through 10 ohm with 22 nF to ground, 6.8 nF in series with RXP and RXN, 82 ohm from each RX pin to the RX centre tap with 10 nF to ground. TX and RX pairs routed as 100 ohm differential.')

et.group('microSD (SPI mode)', [
    Part('J402', 'Connector:Micro_SD_Card_Det_Hirose_DM3AT', 'microSD', 'Connector_Card:microSD_HC_Hirose_DM3AT-SF-PEJM5',
         {'1': 'SD_DAT2', '2': 'SD_CS', '3': 'SPI_MOSI', '4': '+3V3', '5': 'SPI_SCK', '6': 'GND', '7': 'SPI_MISO',
          '8': 'SD_DAT1', '9': 'NC', '10': 'NC', '11': 'GND'}),
    R('R420', '47k', '+3V3', 'SD_DAT2'), R('R421', '47k', '+3V3', 'SD_DAT1'),
    R('R422', '10k', '+3V3', 'SD_CS'),
    C('C420', '10uF', '+3V3', 'GND', fp=C0603), C('C421', '100nF', '+3V3', 'GND', fp=C0402),
])

# ================================================================== field buses
fb = Sheet('Buses', 'buses.kicad_sch', 'CAN, isolated RS-485/422, RS-232')
fb.group('CAN (SN65HVD230), Robust IO J4 pinout', [
    Part('U501', 'Interface_CAN_LIN:SN65HVD230', 'SN65HVD230DR', 'Package_SO:SOIC-8_3.9x4.9mm_P1.27mm',
         {'1': 'CAN_TX', '2': 'GND', '3': '+3V3', '4': 'CAN_RX', '5': 'NC', '6': 'CANL', '7': 'CANH', '8': 'CAN_RS'}),
    C('C501', '100nF', '+3V3', 'GND'),
    R('R501', '10k', 'CAN_RS', 'GND', note='Slope control. 0R for full speed'),
    Part('D501', 'Power_Protection:NUP2105L', 'NUP2105L', 'Package_TO_SOT_SMD:SOT-23', {'1': 'CANH', '2': 'CANL', '3': 'GND'}),
    R('R502', '120', 'CANH', 'CAN_TERM'), JP('JP501', 'CAN TERM', 'CAN_TERM', 'CANL'),
    TERM('J501', 'CAN A', 4, ['CANH', 'CANL', 'CAN_VBUS', 'GND']),
    TERM('J502', 'CAN B', 4, ['CANH', 'CANL', 'CAN_VBUS', 'GND']),
    JP('JP502', 'CAN +V = 5V', 'CAN_VBUS', '+5V'),
    TP('TP501', 'CAN_TX'), TP('TP502', 'CAN_RX'),
], note='Pin 1 CANH, 2 CANL, 3 +V, 4 GND, as Robust IO J4. +V passes between J501 and J502; JP502 joins it to this board 5 V rail only if wanted.')

fb.group('RS-485 / RS-422, isolated (ADM2587E)', [
    Part('U502', 'Interface_UART:ADM2587E', 'ADM2587EBRWZ', 'Package_SO:SOIC-20W_7.5x12.8mm_P1.27mm', {
        '1': 'GND', '2': '+3V3', '3': 'GND', '4': 'RS485_RX', '5': 'GND', '6': 'RS485_DE', '7': 'RS485_TX',
        '8': '+3V3', '9': 'GND', '10': 'GND', '11': 'ISO_GND', '12': 'VISO', '13': 'RS485_Y', '14': 'ISO_GND',
        '15': 'RS485_Z', '16': 'ISO_GND', '17': 'RS485_B', '18': 'RS485_A', '19': 'VISO', '20': 'ISO_GND'},
        note='Receiver always enabled (RE low). No copper under the part on any layer'),
    C('C502', '100nF', '+3V3', 'GND', fp=C0402), C('C503', '10nF', '+3V3', 'GND', fp=C0402),
    C('C504', '10uF', '+3V3', 'GND', fp=C0805), C('C505', '100nF', '+3V3', 'GND', fp=C0402),
    C('C506', '10uF', 'VISO', 'ISO_GND', fp=C0805), C('C507', '100nF', 'VISO', 'ISO_GND', fp=C0402),
    C('C508', '100nF', 'VISO', 'ISO_GND', fp=C0402), C('C509', '10nF', 'VISO', 'ISO_GND', fp=C0402),
    R('R503', '10k', 'RS485_DE', 'GND', note='Driver off until firmware enables it'),
    JP('JP503', '2-WIRE A=Y', 'RS485_A', 'RS485_Y', bridged=True), JP('JP504', '2-WIRE B=Z', 'RS485_B', 'RS485_Z', bridged=True),
    R('R504', '120 0805', 'RS485_A', 'RS485_TA', fp=R0805), JP('JP505', 'TERM A-B', 'RS485_TA', 'RS485_B'),
    R('R505', '120 0805', 'RS485_Y', 'RS485_TY', fp=R0805), JP('JP506', 'TERM Y-Z', 'RS485_TY', 'RS485_Z'),
    R('R506', '390', 'VISO', 'RS485_BP'), JP('JP507', 'BIAS A', 'RS485_BP', 'RS485_A'),
    R('R507', '390', 'ISO_GND', 'RS485_BN'), JP('JP508', 'BIAS B', 'RS485_BN', 'RS485_B'),
    Part('D502', 'Diode:SM712_SOT23', 'SM712', 'Package_TO_SOT_SMD:SOT-23', {'1': 'RS485_A', '2': 'RS485_B', '3': 'ISO_GND'}),
    Part('D503', 'Diode:SM712_SOT23', 'SM712', 'Package_TO_SOT_SMD:SOT-23', {'1': 'RS485_Y', '2': 'RS485_Z', '3': 'ISO_GND'}),
    TERM('J503', 'RS-485/422', 5, ['RS485_A', 'RS485_B', 'RS485_Y', 'RS485_Z', 'ISO_GND'], fp=MC35),
    R('R509', '680', 'VISO', 'LEDISO_A'), LED('D504', 'green', 'ISO_GND', 'LEDISO_A'),
    TP('TP503', 'RS485_TX'), TP('TP504', 'RS485_RX'),
], note='Default is 2-wire RS-485 (JP503, JP504 bridged). Cut both for RS-422 / 4-wire. Decoupling per the ADM2587E datasheet, CHECK placement rules in ADI AN-0971 (isolated supply emissions).')

fb.group('RS-232 (MAX3232E)', [
    Part('U503', 'Interface_UART:MAX3232', 'MAX3232EIPWR', 'Package_SO:TSSOP-16_4.4x5mm_P0.65mm', {
        '1': 'RS232_C1P', '3': 'RS232_C1N', '4': 'RS232_C2P', '5': 'RS232_C2N', '2': 'RS232_VP', '6': 'RS232_VN',
        '16': '+3V3', '15': 'GND', '11': 'RS232_TX', '14': 'RS232_TXD', '13': 'RS232_RXD', '12': 'RS232_RX_T',
        '10': 'GND', '7': 'NC', '8': 'NC', '9': 'NC'}),
    C('C510', '100nF', 'RS232_C1P', 'RS232_C1N'), C('C511', '100nF', 'RS232_C2P', 'RS232_C2N'),
    C('C512', '100nF', 'RS232_VP', 'GND'), C('C513', '100nF', 'RS232_VN', 'GND'), C('C514', '100nF', '+3V3', 'GND'),
    R('R508', '1k', 'RS232_RX_T', 'RS232_RX', note='Lets a bring-up UART on the pogo pad override the transceiver'),
    TERM('J504', 'RS-232', 3, ['RS232_TXD', 'RS232_RXD', 'GND'], fp=MC35),
    TP('TP505', 'RS232_TX'), TP('TP506', 'RS232_RX'),
], note='RS232_TX/RX are GPIO43/44 (UART0). The boot ROM prints on this port at reset.')

# ================================================================== expansion + test
ex = Sheet('Expansion', 'expansion.kicad_sch', 'mikroBUS, Qwiic, header, activity LEDs, pogo pads')
ex.group('Expansion SPI series resistors', [
    R('R601', '33', 'EXP_SCK', 'EXP_SCK_R'), R('R602', '33', 'EXP_MOSI', 'EXP_MOSI_R'),
    R('R603', '33', 'EXP_MISO', 'EXP_MISO_R'),
    R('R604', '10k', '+3V3', 'MB_CS'), R('R605', '10k', '+3V3', 'EXP_CS2'),
])
ex.group('mikroBUS socket', [
    Part('J601', 'Connector_Generic:Conn_01x08', 'mikroBUS L', 'Connector_PinSocket_2.54mm:PinSocket_1x08_P2.54mm_Vertical',
         {'1': 'MB_AN', '2': 'MB_RST', '3': 'MB_CS', '4': 'EXP_SCK_R', '5': 'EXP_MISO_R', '6': 'EXP_MOSI_R', '7': '+3V3', '8': 'GND'}),
    Part('J602', 'Connector_Generic:Conn_01x08', 'mikroBUS R', 'Connector_PinSocket_2.54mm:PinSocket_1x08_P2.54mm_Vertical',
         {'1': 'MB_PWM', '2': 'MB_INT', '3': 'MB_RX', '4': 'MB_TX', '5': 'I2C_SCL', '6': 'I2C_SDA', '7': '+5V', '8': 'GND'}),
    C('C601', '100nF', '+3V3', 'GND'), C('C602', '100nF', '+5V', 'GND'),
    TP('TP601', 'MB_TX'), TP('TP602', 'MB_RX'),
], note='Rows 22.86 mm apart per the mikroBUS standard.')
ex.group('Qwiic and expansion header', [
    Part('J603', 'Connector_Generic_MountingPin:Conn_01x04_MountingPin', 'Qwiic', 'Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal',
         {'1': 'GND', '2': '+3V3', '3': 'I2C_SDA', '4': 'I2C_SCL', 'MP': 'GND'}),
    Part('J604', 'Connector_Generic:Conn_02x07_Odd_Even', 'EXP', 'Connector_PinHeader_2.54mm:PinHeader_2x07_P2.54mm_Vertical',
         {'1': '+3V3', '2': '+5V', '3': 'GND', '4': 'GND', '5': 'EXP_SCK_R', '6': 'EXP_MOSI_R', '7': 'EXP_MISO_R',
          '8': 'EXP_CS2', '9': 'I2C_SDA', '10': 'I2C_SCL', '11': 'EXP_IO', '12': 'LED2_IO48', '13': 'GND', '14': 'GND'}),
])
def _act(n, name, tx, rx):
    u_, c_ = f'U60{n}', f'C60{n + 2}'
    r1, r2, d1, d2 = f'R6{4 + 2 * n:02d}', f'R6{5 + 2 * n:02d}', f'D6{2 * n - 1:02d}', f'D6{2 * n:02d}'
    a = name + '_'
    return [
        Part(u_, f'{L_}:74LVC2G04', '74LVC2G04', 'Package_TO_SOT_SMD:SOT-363_SC-70-6',
             {'1': tx, '2': 'GND', '3': rx, '4': a + 'RXL', '5': '+3V3', '6': a + 'TXL'}, mpn='74LVC2G04GW,125',
             note='Buffers the logic lines so the LEDs do not load them. Output is high while the line is low (active)'),
        C(c_, '100nF', '+3V3', 'GND', fp=C0402),
        R(r1, '470', a + 'TXL', a + 'TXL_A'), LED(d1, 'green', 'GND', a + 'TXL_A'),
        R(r2, '470', a + 'RXL', a + 'RXL_A'), LED(d2, 'yellow', 'GND', a + 'RXL_A'),
    ]
ex.group('Bus activity LEDs (buffered from the 3.3 V logic lines)',
         _act(1, 'CAN', 'CAN_TX', 'CAN_RX') + _act(2, 'RS485', 'RS485_TX', 'RS485_RX') + _act(3, 'RS232', 'RS232_TX', 'RS232_RX'),
         note='The lines idle high. Each LED lights while its line is low, so brightness follows traffic. RS-232 is UART0: its LEDs also show the boot messages.')
ex.group('Bottom-side pogo pads (bring-up fixture)', [
    TP('TP611', 'USB_DP', PAD15), TP('TP612', 'USB_DN', PAD15), TP('TP613', 'EN', PAD15), TP('TP614', 'BOOT', PAD15),
    TP('TP615', 'RS232_TX', PAD15, 'U0TXD'), TP('TP616', 'RS232_RX', PAD15, 'U0RXD'),
    TP('TP617', '+24V', PAD15), TP('TP618', '+5V', PAD15), TP('TP619', '+3V3', PAD15), TP('TP620', 'GND', PAD15),
])

# ================================================================== coupon
cp = Sheet('Coupon', 'coupon.kicad_sch', 'Breakaway impedance test coupon', paper='A4')
lines = [('COUP1', '0.30mm 50mm'), ('COUP2', '0.35mm 50mm'), ('COUP3', '0.40mm 50mm'),
         ('COUP4', '0.35mm 100mm'), ('COUP5', 'CPWG 50mm'), ('COUP6', '0.35mm 50mm no mask')]
parts = []
for i, (net, val) in enumerate(lines):
    parts += [Part(f'J7{2*i+1:02d}', 'Connector:Conn_Coaxial', val, SMA, {'1': net, '2': 'GND'}),
              Part(f'J7{2*i+2:02d}', 'Connector:Conn_Coaxial', val, SMA, {'1': net, '2': 'GND'})]
for p_ in parts: p_.off_board = True      # the coupon is its own board (hardware/coupon)
cp.group('Through lines, SMA edge-launch at each end', parts,
         note='Geometry in docs/stackup.md. Fit SMA connectors only on the lines being measured. These parts are excluded from the main board: the coupon is its own board in hardware/coupon.')

proj.sheets = [pw, mc, lo, et, fb, ex, cp]
proj.root_notes = [
    'Bridges CAN, isolated RS-485/422 and RS-232 to Ethernet, Wi-Fi, BLE, LoRa and USB. Expansion: mikroBUS, Qwiic, SPI/I2C header. Storage: microSD.',
    'Isolated domain: ISO_GND / VISO (RS-485 field side). Everything else is logic GND.',
    'NP = not placed by the assembler: the footprint is left empty for hand fitting or tuning. CHECK = verify against the datasheet before ordering.',
]

def fp_missing():
    out = []
    for s, p in proj.all_parts():
        if not p.fp: out.append(f'{p.ref}: no footprint'); continue
        lib, name = p.fp.split(':')
        if not os.path.exists(f'{FPDIR}/{lib}.pretty/{name}.kicad_mod'):
            out.append(f'{p.ref}: footprint not found: {p.fp}')
    return out

if __name__ == '__main__':
    errs = proj.check() + fp_missing()
    print('\n'.join(errs) or 'pin and footprint check OK')
    out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/cb_out'
    g = proj.write(out)
    print('parts:', sum(1 for _ in proj.all_parts()), ' power-flag nets:', proj.flag_nets)
