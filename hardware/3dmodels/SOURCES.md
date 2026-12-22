# 3D models not in the KiCad 10 library

KiCad 10.0.9 ships no model for these footprints. Each file is a STEP from a public GitHub repo, aligned to our footprint pads (offset/rotation set in the footprint).

| File | Source repo / path | Offset (mm) | Rotate |
|---|---|---|---|
| RJ45_Hanrun_HR911105A_Horizontal.step | Neumi/ethersweep electronic_design/production/ethersweep405/3d_files/HR911105A.step | 4.445, -6.35, 0 | 0,0,0 |
| USB_C_Receptacle_HRO_TYPE-C-31-M-12.step | joric/nrfmicro hardware/nrfmicro.pretty/3d/HRO  TYPE-C-31-M-12.step | -4.47, -3.65, 0 | -90,0,0 |
| L_Bourns_SRP7028A_7.3x6.6mm.step | kaleaditya28897-linux/Pico-COMP hardware/kicad/pico-comp.3dshapes (plain box) | 0 | 0 |
| L_Taiyo-Yuden_NR-40xx.step | martinberlin/H-spi-adapters tinypico-uc8156/parts/3d/IND_TAIYO_NR4018_TAY.step | 0 | 0 |
| LED_WS2812B-2020_PLCC4_2.0x2.0mm.step | rh1tech/frank hardware/frank_nano/3d/ | 0 | 0 |
| Oscillator_SMD_Abracon_ASE-4Pin_3.2x2.5mm.step | sneakers-the-rat/lvds-receiver-official hw/models3d/Oscillator.3dshapes (plain box) | 0 | 0 |
| TestPoint_Keystone_5015_Micro-Minature.step | AHWV/KiCad_custom_libraries 3dmodels/ | 0 | 0 |
| TestPoint_Keystone_5019_Minature.step | Hardware7253/GP1247AI PCB/3D/ | 0 | 0 |

Stock substitutes: HTSSOP-16 (U103) uses HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm.step; the PowerPAD-8 uses TI_SO-PowerPAD-8.step.
No model by design: solder jumpers, mounting holes, 1.5 mm probe pads, the PCB antenna.
