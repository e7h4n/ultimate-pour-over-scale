from eda import *
from align import align,report
def rear():
 s=Board('Rear');A=s.add;R=s.rc
 # top view: X+48.2,12.6-Y. Datum between lock contacts
 pp=[pad(i+1,x,y,1.55,1.55,1.0) for i,(x,y) in enumerate([(-3.05,-1.5),(-3.05,.5),(3.05,-1.5),(3.05,.5),(-1,1.5),(1,1.5)])]
 A('SW1','XKB5858-Z-E','XKB5858',4.7,9.9,(6.6,6.1,5.8),pp,'- KEY_N - GND - -','REL_A COM_A REL_B COM_B AUX_A AUX_B','F',desc='Check 2-4 closed only LOCK. C780038')
 # Connector faces rear. 0.6 mm slots per HRO drawing. Numbering relative to front-facing datum.
 pp=[];ns={}
 for x,i,n in zip([-3.2,-2.4,-1.75,-1.25,-.75,-.25,.25,.75,1.25,1.75,2.4,3.2],'A1B12 A4B9 B8 A5 B7 A6 A7 B6 A8 B5 B4A9 B1A12'.split(),'GND BUS - CC1 - - - - - CC2 BUS GND'.split()):
  pp.append(pad(i,-x,2.474,.6 if abs(x)>2 else .3,1.3));ns[i]=n
 for i,(x,y) in enumerate([(4.325,-1.706),(4.325,2.474),(-4.325,2.474),(-4.325,-1.706)]):
  z=2.1 if y<0 else 1.8;pp.append(pad(i+1,-x,-y,1.02,z,(.6,z-.4)));ns[str(i+1)]='GND'
 for x in [-2.9,2.9]:pp.append(pad('',x,1.206,.64,.64,.64))
 A('J1','TYPE-C-31-M-12','HRO16',18.2,4.58,(8.94,7.35,3.2),pp,ns,side='F',desc='HRO C165948 charge only. Check actual shell setback.')
 # centerline y 15, component side
 A('J2','H01 rear','Wire',12.6,14.85,(8,2,.95),wires(4,2,1.35,2.25),'VBUS GND KEY_N GND',side='F')
 R('R1','5k1 1%',19.45,8.95,'GND','CC1',1,side='F')
 R('R2','5k1 1%',16.95,8.95,'GND','CC2',1,side='F')
 A('D1','PESD5V0S1BA','SOD323',14.8,10.83,(2.6,1.3,1.15),pair(2.16,.86,.84),'BUS GND',side='B')
 R('F1','SF-1206FP125-2',15.45,11.30,'BUS','VBUS',1,'1206','F','1.25A cable protection only. 90mOhm typ.')
 R('C1','1u 16V',17.8,11.7,'VBUS','GND',0,'0603','F')
 for k in [1,2]:A('D'+str(k+1),'ESD5Z5V0','SOD523',18+(-1 if k==2 else 1)*1.35,8.6,(1.6,.85,.7),pair(1.43,.65,.63),'CC'+str(k)+' GND','K A','B',1)
 align(s);report(s);s.save();return s
def main():
 s=Board('Main');A=s.add;R=s.rc;T=s.tp
 s.sec='01    Panel   /   R1 rotated CW'
 nets=[row['Net'] for row in csv.DictReader(open(src/'R1.csv')) if row['Ref']=='J2']
 nets=[{'NC':'-','TOUCH3V3':'V33','3V0':'VIO'}.get(n,n) for n in nets]
 p=[pad(i+1,-.91 if i%2==0 else .91,(i//2-7)*.35,.38,.18) for i in range(30)]
 p+=[pad(31+i,x,y,.3,.52) for i,(x,y) in enumerate([(.95,-3.155),(-.95,-3.155),(.95,3.155),(-.95,3.155)])]
 A('J1','BM23FR0.6-30DS-0.35V(51)','BM23',60.6,24.85,(2.4,6.8,.3),p,nets,'GND GND SDA GND SCL ELVSS TP_RST ELVSS INT GND TOUCH ELVDD GND ELVDD CK_P VCI CK_N GND GND SWIRE D0_P XRES D0_N TE GND OTP VDDIO GND GND GND MP MP MP MP','F',desc='Panel mapping per Link-R1. Check flex.')
 s.sec='02    Mechanical interface'
 A('J2','H01 main','Wire',2.1,17.7,(2.25,7.6,.95),[pad(i+1,0,(i-1.5)*2,2.25,1.35) for i in range(4)],'GND KEY_N GND VBUS')
 A('J3','H02 protected pack','Wire',77.75,2,(6.4,2.3,1.35),wires(3,2.3,1.55,2.3),'BAT PACK_TS GND')
 for k,x in enumerate((62.7,70.5)):
  j=str(k+1);A('J'+str(4+k),'SENSE LINK '+j,'Wire',x,1.92,(6.8,2,.8),wires(4,1.65,1.12,2.1),f'AV3 P{j} N{j} GND','EX+ SIG+ SIG- EX-')
 A('J6','10k SPMM','Wire',16.5,1.8,(3.7,2,.55),wires(2,1.9,1.22,1.95),'NTC GND')
 A('J7','PUI BTL','Wire',12.65,22.7,(4,1.8,.65),wires(2,2.5,1.3,1.7),'SPK_N SPK_P')
 # EXTEND
 # Panel rails and bias
 s.sec='01    Panel   /   R1 rotated CW'
 sot5=[pad(i+1,x,y,1.05,.56) for i,(x,y) in enumerate([(-1.12,-.95),(-1.12,0),(-1.12,.95),(1.12,.95),(1.12,-.95)])]
 # SOT23-5 top view: left 1..3 from top to bottom
 def ldo(r,v,x,y,out,en):
  A('U'+str(r),'TPS7A20'+v+'PDBVR','SOT23-5',x,y,(2.9,3,1.45),sot5,['V33','GND',en,'-',out],'IN GND <EN NC >OUT')
 ldo(4,'30',58.7,16,'VIO','IO_EN')
 ldo(5,'33',62.7,16,'VCI','VCI_EN')
 A('U6','TPS65631WDSKR','DSK10',69.1,24.3,(2.5,2.5,.9),so(10,.5,2.3,.6,.25)+[pad(11,0,0,1.2,2)],'SWP GND BOOST BOOST GND BIAS INV SWN V33 V33 GND','SWP PGND OUTP FBS AGND <CTRL OUTN SWN AVIN PVIN EP')
 for k,(x,y,n,m) in enumerate([(74.2,23,'SWP','V33'),(64.45,24,'GND','SWN')]):
  A('L'+str(k+3),'SWPA4030S100MT','SWPA4030',x,y,(4.1,4.1,3.1),pair(3.2,1.6,3.5),[n,m],a=2)
 A('U7','SN74LVC1G08DBVR','SOT23-5',56.1,21,(2.9,3,1.45),sot5,'CTRL ARM GND BIAS V33','<A <B GND >Y VCC')
 # fixed bulk locations; complete small decoupling and passive placement after major parts
 R('C30','10u 25V',68.6,21.35,'V33',size='0805')
 R('C31','10u 25V',71.8,27.25,'BOOST',size='0805')
 R('C32','10u 25V',65.7,27.55,'INV',size='0805')
 R('R31','DNP 0 ISO+',68.9,28.5,'BOOST','ELVDD',size='0603',desc='OPEN before panel test')
 R('R32','DNP 0 ISO-',68.9,30,'INV','ELVSS',size='0603',desc='OPEN before panel test')
 T('TP1',63,30,'SWIRE');T('TP2',72,30,'BOOST');T('TP3',65.5,30,'INV')
 T('TP4',74,30,'GND')
 # Star sense at C31+ only
 s.link("BOOST",1,.25,(70.25,24.3),(70.96,24.3),(72.1,25.44),(72.1,25.95),(72.775,26.625),(72.775,27.25))
 s.link("BOOST",1,.12,(70.25,24.8),(71,24.8),(71.75,25.55),(71.75,26.65),(72.35,27.25),(72.775,27.25))
 # Matched MIPI launch crossing CK by switching sides
 s.sec='02    P4X   /   boot and memory'
 gp={4:'CTRL',5:'RST_IN',6:'ARM',7:'SDA',8:'SCL',9:'IO_EN',10:'VCI_EN',11:'I2S_CK',12:'I2S_WS',13:'I2S_D',14:'AMP_EN',15:'A_PD',16:'A1_CK',17:'A1_RDY',18:'A2_CK',19:'A2_RDY',20:'TE',21:'TP_INT',22:'TP_RST',23:'T_EX',24:'DBG_DM',25:'DBG_DP',26:'N_IRQ',27:'N_RST',28:'PG_N',29:'CHG_N',30:'TF_CD',31:'N_SDA',32:'N_SCL',33:'C6_EN',35:'BOOT',36:'STRAP',37:'P4_TX',38:'P4_RX',39:'TF0',40:'TF1',41:'TF2',42:'TF3',43:'TF_CLK',44:'TF_CMD',45:'RAD0',46:'RAD1',47:'RAD2',48:'RAD3',49:'RAD_CLK',50:'RAD_CMD',51:'LINK_TX',52:'LINK_RX',53:'TF_EN'}
 p4=['IO'+str(i) for i in range(1,9)]+['LP']+['IO'+str(i) for i in range(9,20)]+['VIO0','IO20','IO21','IO22','IO23']+'''HP0 FCS FQ FWP VFLASH FHOLD FCK FD DRX D1_P D1_N CK_N CK_P D0_P D0_N DPHY CSI0N CSI0P CSICKP CSICKN CSI1N CSI1P CRX USB_DM USB_DP USBPHY IO24 IO25 HP1 IO26 IO27 IO28 IO29 PS0 IO30 IO31 VIO4 IO32 IO33 IO34 IO35 PS1 IO36 IO37 IO38 LDO_F LDO_PS LDO3 LDO4 V_LDO HP2 V_DCC FB_DCC EN_DCC IO39 IO40 IO41 IO42 IO43 VIO5 IO44 IO45 IO46 IO47 IO48 HP3 IO49 IO50 IO51 IO52 VIO6 IO53 IO54 XTAL_N XTAL_P ANA VBAT PU IO0 EP'''.split()
 fixed=dict(zip('LP VIO0 HP0 FCS FQ FWP VFLASH FHOLD FCK FD DRX CK_N CK_P D0_P D0_N DPHY CRX HP1 PS0 VIO4 PS1 LDO_F LDO_PS LDO3 V_LDO HP2 V_DCC FB_DCC EN_DCC VIO5 HP3 VIO6 XTAL_N XTAL_P ANA VBAT PU EP'.split(),'V33 V33 HP FCS FQ FWP FLASH FHOLD FCK FD DSI_R CK_N CK_P D0_P D0_N PHY CSI_R HP PSRAM V33 PSRAM FLASH PSRAM PHY V33 HP V33 FB_HP EN_HP V33 HP V33 XN XP V33 V33 PU GND'.split()))
 pnet=[gp.get(int(n[2:]),'-') if n.startswith('IO') else fixed.get(n,'-') for n in p4]
 assert pnet[36:40]==['CK_N','CK_P','D0_P','D0_N'] and pnet[78]=='EN_HP'
 pins=[('>' if i in [4,5,6,9,10,11,12,13,14,15,16,18,22,23,27,37,43,49,51,53] else '<' if i in [17,19,20,21,26,28,29,30,38,52] else '=')+n if n.startswith('IO') and (i:=int(n[2:])) in gp else n for n in p4]
 A('U1','ESP32-P4NRW32X','QFN104',42,25.85,(10,10,.9),qfn(104,9.8,7.5,.35,.62,.18),pnet,pins,a=-1,desc='v3.x only; EP window paste, capped filled vias')
 A('U2','W25Q128JVSIQ','SO208',52.05,16.5,(8,5.3,2.2),so(8,1.27,7.4,1.45,.61),'FCS FQ FWP GND FD FCLK FHOLD FLASH','<CS =Q =WP GND =D <CLK =HOLD VCC',a=2)
 A('Y1','40MHz 10ppm CL8p','3225',34.6,23,(3.2,2.5,.95),[pad(k+1,x,y,1.35,1.1) for k,(x,y) in enumerate([(-1.13,.87),(1.13,.87),(1.13,-.87),(-1.13,-.87)])],'XN GND XP GND',desc='Re-check ESR and CL vs actual part')
 for i,n in enumerate(['GND','V33','PU','BOOT','P4_TX','P4_RX','DBG_DP','DBG_DM']):T('TP'+str(10+i),33.8+i*1.75,12.9,n)
 # radio module is on B, antenna off PCB toward +Y
 s.sec='03    Wireless   /   storage'
 nn={1:'GND',2:'GND',3:'V33',5:'LINK_TX',6:'LINK_RX',8:'C6_EN',11:'GND',14:'GND',22:'C6_STRAP',23:'C6_BOOT',24:'RAD_CMD',25:'RAD_SCK',26:'RAD0',27:'RAD1',28:'RAD2',29:'RAD3',30:'C6_RX',31:'C6_TX',**{k:'GND' for k in range(36,54)}}
 cn={5:'<IO2',6:'>IO3',8:'<EN',22:'IO8',23:'IO9',24:'=IO18',25:'<IO19',26:'=IO20',27:'=IO21',28:'=IO22',29:'=IO23',30:'<RX0',31:'>TX0'}
 A('U3','ESP32-C6-MINI-1-H8','C6MINI',7.25,3.45,(13.2,16.6,2.5),[pad(*v) for v in json.load(open(src/'c6.json'))],[nn.get(k,'-') for k in range(1,54)],cn,desc='Espressif pitch, EP49 corner simplified; antenna overhang 4.85')
 for i,n in enumerate(['C6_BOOT','C6_EN','C6_RX','C6_TX','GND']):T('TP'+str(20+i),15.4+i*1.65,9.7,n)
 q=[pad(i+1,x,-5.28,.6,1.3) for i,x in enumerate([2.24,1.14,.04,-1.06,-2.16,-3.26,-4.36,-5.46,-6.56])]
 q+=[pad(i+10,x,y,1.2,h) for i,(x,y,h) in enumerate([(-7.76,-4.43,1.4),(-7.76,5.28,2),(7.76,5.28,2),(6.92,-4.43,1.4)])]+[pad('',x,5.566,1.05,1.05,1.05) for x in [-4.95,3.05]]
 A('J8','TF-01A C91145','TF01A',23.8,18.35,(16.1,14.5,2.1),q,'TF2 TF3 TF_CMD SD3 TF_SCK GND TF0 TF1 TF_CD GND GND GND GND','DAT2 DAT3 CMD VDD CLK VSS DAT0 DAT1 CD SH SH SH SH',desc='Insert card before board, access with base removed TBD')
 # NFC breakout only. pads, DNP reader
 A('U11','TPS22918DBVR','SOT23-6',29.95,6.15,(2.9,3,1.45),so(6,.95,2.24,1.0,.56),'V33 GND TF_EN TF_CT SD3 SD3','VIN GND <ON CT QOD >VOUT')
 A('J9','NFC reserve NC','Wire',31.7,2.1,(5.7,1.6,.04),wires(6,1,.64,1.6),'GND V33 N_SDA N_SCL N_RST N_IRQ',desc='DNP reader; verify slot with mechanical')
 s.sec='04    Power   /   cell and core'
 A('U8','BQ24074RGTR','RGT16',42,5.1,(3,3,1),qfn(16,2.9,1.68,.5,.62,.25),'PACK_TS CELL CELL GND GND SYS PG_N GND CHG_N SYS SYS ILIM VBUS TMR - ISET GND','TS BAT BAT CE EN2 EN1 !PG GND !CHG OUT OUT ILIM IN TMR ITERM ISET EP',desc='USB500. TS for protected 1S pack only')
 A('U9','TPS63021DSJR','DSJ14',51.8,6.4,(3,4,1.1),so(14,.5,2.8,.60,.24)+[pad(15,0,0,1.58,2.85)]+[pad(15,k*x,y*1.8,.20,.8) for k in (-1,1) for x in (.23,.69) for y in (-1,1)],'SYS GND V33 V33 V33 LX2 LX2 LX1 LX1 SYS SYS RUN SYS - GND','VINA GND FB OUT OUT L2 L2 L1 L1 VIN VIN <EN PS PG EP',a=2)
 A('L1','XFL4020-152MEC','XFL4020',51.8,2.1,(4,3.9,2.2),pair(3,1.32,3.3),'LX1 LX2',a=0)
 A('Q1','AO3401A','SOT23',36.9,4,(2.9,3,1.3),[pad(1,-1.1,-.95,1,.65),pad(2,-1.1,.95,1,.65),pad(3,1.1,0,1,.65)],'KEY_N SYS RUN','G S D')
 A('U10','TLV62569DBVR','SOT23-5',35.3,16.2,(2.9,3,1.4),sot5,'EN_HP GND LX_HP V33 FB_HP','<EN GND SW IN FB')
 A('L2','XAL4020-222ME','XAL4020',40.25,16.5,(4,4,2.2),pair(3,1.35,3.35),'LX_HP HP',a=2)
 R('F2','SF-1206FP300-2',56.6,3.2,'BAT','CELL',0,'1206',desc='Pack PCM mandatory. Check time-current and inrush')
 for i,n in enumerate(['CELL','SYS','VBUS','RUN','HP','PSRAM','PHY','FLASH']):T('TP'+str(30+i),34+i*1.75,10.5,n)
 s.sec='05    Bridges   /   ratio temperature'
 R('FB3','BLM18PG121SN1',60.3,7.2,'V33','AV3',0,'0603')
 A('U12','ADS1115IDGSR','MSOP10',19.7,6.5,(5,3,1.1),so(10,.5,5,.94,.28),'GND T_ALERT GND NTC T_EX VSENSE GND V33 SDA SCL','ADDR !ALERT GND AIN0 AIN1 AIN2 AIN3 VDD =SDA <SCL')
 for i,x in enumerate([69.3,80.1],1):
  A('U'+str(12+i),'ADS1232IPWR','TSSOP24',x,12,(6.4,7.8,1.2),so(24,.65,5.8,1.3,.34),f'V33 GND GND - GND GND GND GND CP{i} CN{i} INP{i} INN{i} GND GND GND AV3 GND AV3 V33 V33 V33 A_PD A{i}_CK A{i}_RDY','DVDD DGND CLKIN XTAL2 GND GND TEMP A0 CAP CAP AINP1 AINN1 AINN2 AINP2 REFN REFP AGND AVDD GAIN0 GAIN1 SPEED <PDWN <SCLK >DRDY',a=2)
 R('R86','10k',73.8,17.1,'A_PD')
 R('R87','47k',71.8,17.1,'A1_CK')
 R('R88','47k',82.3,17.1,'A2_CK')
 T('TP40',83.9,18.4,'AV3');T('TP41',22,3,'T_ALERT')
 s.sec='06    Audio   /   floating BTL'
 A('U15','MAX98357AETE+T','TQFN16',10.7,17.7,(3,3,.85),qfn(16,2.9,1.55,.5,.64,.25),'I2S_D GAIN GND AMP_EN - - V33 V33 OUTP OUTN GND - - I2S_WS GND I2S_CK GND','<DIN GAIN GND <SD NC NC VDD VDD >OUTP >OUTN GND NC NC <LRCLK GND <BCLK EP')
 R('FB1','BLM18PG121SN1',10,20.6,'SPK_P','OUTP',0,'0603')
 R('FB2','BLM18PG121SN1',13.4,20.6,'SPK_N','OUTN',0,'0603')
 s.sec='02    P4X   /   boot and memory'
 R('C80','12p C0G',33.7,20.8,'XP');R('C81','12p C0G',35.2,25.2,'XN')
 s.keep.append([36,16.5,39.2,17.65])
 # passives below
 # Dedicated ESD on each DSI line. CK_N and D0_P clamps lie on B before transition, others on F.
 for k,(n,x,y,d,L) in enumerate([('CK_P',55,24.85,-1,0),('CK_N',48.35,24.58,-1,1),('D0_P',48.35,25.675,1,1),('D0_N',55,26.25,1,0)]):
  # D0_P clamp requires outward escape on F. use separate return in gap by locally spreading pairs
  if k==2:x,y,d,L=56.6,26.35,-1,0
  if k==3:y=26.7
  A('D'+str(10+k),'TPD1E01B04DPYR','DPY',x,y+.35*d,(.52,1.05,.44),[pad(1,0,-.35*d,.50,.30),pad(2,0,.35*d,.5,.3)],n+' GND','IO IO',side='B' if L else 'F',direct=True)
 # routes for 500 Mb/s
 for n,x,y,b,t in [
 ('CK_N',50.6,25.025,[(46.9,24.975),(47.65,24.975),(48.045,24.58),(50.155,24.58)],[(50.775,25.2),(59.69,25.2)]),
 ('CK_P',49.55,25.025,[(46.9,25.325),(49.25,25.325)],[(49.995,24.58),(51,24.58),(51.27,24.85),(59.69,24.85)]),
 ('D0_P',50.05,25.78,[(46.9,25.675),(49.945,25.675)],[(51.3,25.78),(51.87,26.35),(57.25,26.35),(57.7,25.9),(59.69,25.9)]),
 ('D0_N',50.8,26.375,[(46.9,26.025),(49.1,26.025),(49.45,26.375)],[(51.125,26.7),(57.5,26.7),(57.95,26.25),(59.69,26.25)])]:
  s.link(n,1,.108,*b,(x,y));s.via(n,x,y);s.link(n,0,.108,(x,y),*t)
 for x,y in [(49.72,23.92),(50.72,24.01),(50.15,27.18),(51.45,27.4),(48.35,23.44),(55,23.65),(56.6,25.65),(55,27.4)]:
  s.via('GND',x,y)
 # place remaining passives near their target by sorting candidate sites
 from pack import placer
 P=placer(s)
 s.sec='01    Panel   /   R1 rotated CW'
 P('C33','100n',66.8,23,'V33')
 for i,(x,y,n) in enumerate([(59,13.7,'V33'),(56.5,16,'VIO'),(63,13.5,'V33'),(60.6,17,'VCI'),(60,20,'VIO'),(61.8,24,'VCI'),(59.5,23,'V33'),(56,19,'V33')]):P('C'+str(34+i),'1u' if i not in [4,7] else '100n',x,y,n,side='F' if 4<=i<=6 else 'B')
 for k,(v,x,y,n,m) in enumerate([('10k',66,25,'BIAS','GND'),('10k',57,20,'CTRL','GND'),('10k',57,21,'ARM','GND'),('1k',62,26,'RST_IN','XRES'),('10k',63,27,'XRES','GND'),('10k',58,23,'TP_RST','GND'),('4k7',57,22,'SCL','V33'),('4k7',56,23,'SDA','V33'),('47k',60,17,'IO_EN','GND'),('47k',64,17,'VCI_EN','GND'),('10k',58,25,'TP_INT','V33')]):P('R'+str(33+k),v,x,y,n,m,side='F' if 3<=k<=7 or k==10 else 'B')
 s.sec='02    P4X   /   boot and memory'
 for k,(x,y,n) in enumerate([(39.2,20,'V33'),(44.6,20,'V33'),(47.5,21.5,'HP'),(48,22.8,'FLASH'),(48,26.4,'PHY'),(46,31.6,'HP'),(44.3,31.6,'PSRAM'),(43.2,31.6,'V33'),(41.4,31.6,'PSRAM'),(38.5,31.6,'FLASH'),(38.2,31.7,'PSRAM'),(37,31.5,'PHY'),(36.1,30,'V33'),(36.2,29.4,'HP'),(36.1,28.7,'V33'),(36,26.5,'V33'),(36,25.2,'HP'),(36.5,23.5,'V33'),(36.3,22.1,'V33'),(36.5,21.7,'V33'),(56.5,18.4,'FLASH')]):
  P('C'+str(50+k),'1u' if k in [9,10,11] else '100n',x,y,n,side='F' if 6<=k<=8 else 'B')
 for k,(x,y,n) in enumerate([(35,30,'V33'),(35,28,'V33'),(35,21,'V33'),(45,18,'V33'),(42,19,'HP'),(37,22,'PU'),(47,23,'FLASH'),(42,31.5,'PSRAM'),(48,27,'PHY')]):
  P('C'+str(71+k),'22u 6V3' if k==4 else '10u 10V' if k<5 else '1u',x,y,n,size='0603' if k<5 else '0402',side='F' if k in [0,1,2,7] else 'B')
 for k,(v,x,y,n,m) in enumerate([('4k02 1%',48.1,24,'DSI_R','GND'),('4k02 1%',48.3,28.9,'CSI_R','GND'),('22R',48.3,23,'FCK','FCLK'),('10k',37,21,'PU','V33'),('10k',42,31,'BOOT','V33'),('10k',41,31,'STRAP','V33'),('10k',47,21,'FCS','FLASH'),('10k',47,22,'FWP','FLASH'),('10k',48,23,'FHOLD','FLASH')]):P('R'+str(51+k),v,x,y,n,m,side='F' if k in [4,5] else 'B')
 # Y network fixed
 s.sec='03    Wireless   /   storage'
 for k,(v,x,y,n,m) in enumerate([('10k',14,7,'C6_EN','V33'),('10k',7,12,'C6_BOOT','V33'),('10k',8,12,'C6_STRAP','V33'),('22R',34,29,'TF_CLK','TF_SCK'),('22R',36,22,'RAD_CLK','RAD_SCK')]+[('10k',21+j,11,n,'SD3' if j<5 else 'V33') for j,n in enumerate('TF0 TF1 TF2 TF3 TF_CMD TF_CD'.split())]+[('10k',5+j,12,n,'V33') for j,n in enumerate('RAD0 RAD1 RAD2 RAD3 RAD_CMD'.split())]):P('R'+str(60+k),v,x,y,n,m,side='F' if k in [3,4] else 'B')
 for k,(v,x,y,n) in enumerate([('100n',14,4,'V33'),('10u',14,5,'V33'),('1u',14,7,'C6_EN'),('100n',25,12,'SD3'),('10u',25,11,'SD3')]):P('C'+str(82+k),v,x,y,n,size='0603' if v=='10u' else '0402')
 P('R76','47k',31,8,'TF_EN')
 P('C87','1n C0G',28,7,'TF_CT')
 P('C88','1u',31,5,'V33')
 for name in ['R63','R64']:
  q=s.parts[name];q['p']=rot(q['p'],2,False)
 s.sec='04    Power   /   cell and core'
 for k,(v,x,y,n,m) in enumerate([('2k00',42,3,'ISET','GND'),('3k92',43,5,'ILIM','GND'),('69k8',42,3,'TMR','GND'),('10k',42,7,'CHG_N','V33'),('10k',42,7,'PG_N','V33'),('47k',37,2,'KEY_N','SYS'),('100k',35,4,'RUN','GND'),('499k 1%',34,14,'FB_HP','HP'),('499k 1%',34,15,'FB_HP','GND'),('33k 0.1%',35,6,'RUN','VSENSE'),('10k 0.1%',35,7,'VSENSE','GND')]):P('R'+str(1+k),v,x,y,n,m)
 P('C1','22p C0G',34,15,'FB_HP','HP')
 for k,(v,x,y,n) in enumerate([('10u',44,5,'CELL'),('10u',41,7,'SYS'),('1u',40,4,'VBUS'),('10u',54,6,'SYS'),('10u',54,8,'SYS'),('22u',49,6,'V33'),('22u',49,8,'V33'),('22u',51,9,'V33'),('100n',54,8,'SYS'),('10u',34,18,'V33'),('22u',43,16,'HP'),('1n',36,2,'KEY_N'),('10n',23,6,'VSENSE'),('10u',45,6,'SYS'),('22u',49,3,'V33')]):
  P('C'+str(2+k),v+' 10V',x,y,n,'SYS' if n=='KEY_N' else 'GND',size='0805' if v=='22u' else '0603' if v in ['1u','10u'] else '0402')
 s.sec='05    Bridges   /   ratio temperature'
 for k,(v,x,y,n) in enumerate([('1u',62,6,'V33'),('4u7',58,6,'AV3'),('100n',22,6,'V33'),('10n',17,4,'NTC')]):P('C'+str(90+k),v,x,y,n,size='0603' if k==1 else '0402')
 P('R80','10k 0.05% 10ppm',17,4,'T_EX','NTC',size='0603')
 P('R81','10k',22,6,'T_ALERT','V33')
 for i,x in enumerate([69.3,80.1],1):
  for j,(v,dx,y,n,m) in enumerate([('100R 0.1%',-2,6.5,f'P{i}',f'INP{i}'),('100R 0.1%',2,6.5,f'N{i}',f'INN{i}')]):P('R'+str(82+(i-1)*2+j),v,x+dx,y,n,m)
  for j,(v,dx,y,n,m) in enumerate([('100n',-4,10,f'CP{i}',f'CN{i}'),('100n',0,7.2,f'INP{i}',f'INN{i}'),('1n C0G',-3.9,8.5,f'INP{i}','GND'),('1n C0G',4,8.5,f'INN{i}','GND'),('100n',4.3,11,'AV3','GND'),('100n',4.2,9.8,'AV3','GND'),('100n',-4.1,15.5,'V33','GND'),('1u',4.25,12,'AV3','GND')]):P('C'+str(100+(i-1)*8+j),v,x+dx,y,n,m)
 s.sec='02    P4X   /   boot and memory'
 P('C89','10n',48,27,'PHY')
 s.sec='06    Audio   /   floating BTL'
 P('C20','100n',8,17,'V33');P('C21','10u',7,17,'V33',size='0603')
 P('R20','100k',13,17,'GAIN','V33')
 P('R21','10k',12,18,'AMP_EN','GND')
 for i,n in enumerate(['SPK_P','SPK_N']):P('C'+str(22+i),'470p C0G',10+4*i,21,n)
 s.parts=dict(sorted(s.parts.items(),key=lambda a:a[1]['sec']))
 align(s)
 from direct import place
 place(s);report(s);s.save();return s
if __name__=='__main__':main()
