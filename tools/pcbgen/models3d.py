import re,sys,glob
K='${KICAD10_3DMODEL_DIR}/'
STOCK={'Package_SO.3dshapes/HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm':'Package_SO.3dshapes/HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm',
       'Package_SO.3dshapes/HTSOP-8-1EP_3.9x4.9mm_Pitch1.27mm':'Package_SO.3dshapes/TI_SO-PowerPAD-8'}
# name -> (file, offset, rotate)
CUST={'RJ45_Hanrun_HR911105A_Horizontal':('RJ45_Hanrun_HR911105A_Horizontal.step',(4.445,-6.35,0),(0,0,0)),
 'USB_C_Receptacle_HRO_TYPE-C-31-M-12':('USB_C_Receptacle_HRO_TYPE-C-31-M-12.step',(-4.47,-3.65,0),(-90,0,0)),
 'L_Bourns_SRP7028A_7.3x6.6mm':('L_Bourns_SRP7028A_7.3x6.6mm.step',(0,0,0),(0,0,0)),
 'L_Taiyo-Yuden_NR-40xx':('L_Taiyo-Yuden_NR-40xx.step',(0,0,0),(0,0,0)),
 'LED_WS2812B-2020_PLCC4_2.0x2.0mm':('LED_WS2812B-2020_PLCC4_2.0x2.0mm.step',(0,0,0),(0,0,0)),
 'Oscillator_SMD_Abracon_ASE-4Pin_3.2x2.5mm':('Oscillator_SMD_Abracon_ASE-4Pin_3.2x2.5mm.step',(0,0,0),(0,0,0)),
 'TestPoint_Keystone_5015_Micro-Minature':('TestPoint_Keystone_5015_Micro-Minature.step',(0,0,0),(0,0,0)),
 'TestPoint_Keystone_5019_Minature':('TestPoint_Keystone_5019_Minature.step',(0,0,0),(0,0,0))}
f=lambda v:' '.join(('%g'%x) for x in v)
pat=re.compile(r'\(model "\$\{KICAD10_3DMODEL_DIR\}/([^"]+)\.wrl"(\s*)\(offset \(xyz [^)]*\)\)(\s*)\(scale \(xyz [^)]*\)\)(\s*)\(rotate \(xyz [^)]*\)\)')
def sub(m):
    p,a,b,c=m.groups(); name=p.split('/')[-1]
    if name in CUST:
        fn,o,r=CUST[name]
        return f'(model "${{KIPRJMOD}}/3dmodels/{fn}"{a}(offset (xyz {f(o)})){b}(scale (xyz 1 1 1)){c}(rotate (xyz {f(r)}))'
    p=STOCK.get(p,p)
    return m.group(0).replace(m.group(1)+'.wrl',p+'.step')
for fn in sys.argv[1:]:
    s=open(fn).read(); n=len(pat.findall(s)); s2=pat.sub(sub,s)
    open(fn,'w').write(s2); print(fn.split('/')[-1],n,s2.count('.wrl"'))
