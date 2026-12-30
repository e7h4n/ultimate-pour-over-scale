"""A5 R3. Board-local coordinates in mm. Engineering candidates, see review."""
from eda import pad,so,pair,rot
def apply(s):
 P=s.parts
 def net(ref,i,n,name=None):
  P[ref]['ns'][str(i)]=n
  if name is not None:P[ref]['pn'][str(i)]=name
 def move(r,x,y,front=False):
  p=P[r];p.update(x=x,y=y)
  if front and p['side']=='B':p.update(side='F',p=rot(p['p']))
 def rc(r,v,x,y,a,b='GND',d=0,sz='0402',note=''):
  s.rc(r,v,x,y,a,b,a=d,size=sz,side='F',desc=note)
 # Local default states even with the opposite domain unpowered.
 for r in ['R81','TP41','J9']:del P[r]
 net('U12',2,'-')
 net('U1',23,'N_PWR_EN','>IO21')
 net('U1',24,'TP_RST_H')
 net('U1',64,'OFF_OK','>IO33')
 net('U3',12,'TP_INT','<IO0')
 net('U3',13,'P4_EN','>IO1')
 net('U3',19,'OFF_OK','<IO14')
 net('U9',12,'P4_EN')
 for r,i in [('J1',11),('U3',3),('C82',1),('C83',1),('R60',2),('R61',2),('R62',2),('R43',2),('R38',2)]:net(r,i,'VAON')
 net('J1',3,'TP_SDA')
 net('J1',5,'TP_SCL')
 P['J1']['desc']='Verify GT9886 VDD and VIO isolation on actual flex. VAON pin 11. Display links OPEN pending qualification.'
 P['U9']['desc']='3.3 V main buck-boost. C6 GPIO1 high to run. PS/SYNC high for forced PWM. Measure full discharge.'
 s.sec=P['U9']['sec']
 move('Q1',33.5,5.4,True)
 move('R6',30.9,5.25,True)
 move('C13',31.45,7.62,True)
 move('R7',35.8,5.4,True)
 move('TP30',46.65,1.28)
 move('TP31',44.8,1.3)
 move('TP33',38.65,11.1)
 move('C3',39.29,9.86)
 move('U11',24.67,5.72)
 move('C87',23.63,8.26,True)
 move('C88',24.95,5.78,True)
 move('R76',29.23,9.46,True)
 move('C85',22.18,8.5)
 move('C86',24.44,8.45)
 move('C14',19.65,3.65,True)
 move('R11',21.68,3.65,True)
 move('R10',20.53,1.02,True)
 P['R6']['val']='470k'
 P['R7']['val']='68k'
 P['R7']['desc']='AO3401A leak plus EN. 5.1uA screen with 68k +1 percent below 0.4V.'
 P['Q1']['desc']='KEY_N from latching SW1. RUN enables only U16. Hardware OFF bypasses firmware.'
 net('R10',1,'V_MON')
 P['R10']['desc']='SYS monitor only. USB can hold SYS up. Do not infer cell state of charge.'
 s.add('U19','TPS22919DCKR','DCK6',27.94,7.12,(2.1,2.1,1.1),so(6,.65,2.2,.9,.4),
       'SYS GND V33 - V_MON V_MON','IN GND <ON NC QOD >OUT','F',2,'Gate SYS sense with V33. QOD to OUT.')
 rc('C149','1u 10V',29.9,7.74,'SYS','GND',1)
 # Always-on power. Fixed 3V3, PS/SYNC low.
 s.add('U16','TPS63031DSKR','DSK10',41.55,8.75,(2.5,2.5,.8),so(10,.5,2.3,.60,.25)+[pad(11,0,0,1.2,2)],
       'VAON LX_A2 GND LX_A1 SYS RUN GND SYS GND VAON GND','>VOUT L2 PGND L1 VIN <EN PS VINA GND FB EP','F',0,'Power-save mode. Local input and output ceramics. Verify peak C6 + touch load at lowest SYS.')
 s.add('L5','LPS3015-152MRC','LPS3015',37.75,8.75,(3,3,1.5),pair(2.48,1.25,2.8),'LX_A2 LX_A1','','F',1,'1.5uH. Check manufacturer land pattern and saturation margin.')
 rc('C141','10u 10V',40.24,6.29,'VAON','GND',2,'0603')
 rc('C142','10u 10V',40.24,5.04,'VAON','GND',2,'0603')
 rc('C143','10u 10V',40.7,11.12,'SYS','GND',2,'0603')
 rc('C144','100n 10V',44.27,8.01,'SYS','GND',1)
 rc('R143','100k',54.45,5.3,'P4_EN')
 rc('R144','100k',68.3,12.12,'OFF_OK')
 # TI TCA9517A powered-off high impedance, EN tied to switched B-side supply.
 s.sec=P['J1']['sec']
 s.add('U18','TCA9517ADGKR','DGK8',67.55,17.4,(4.9,3,1.1),so(8,.65,4.4,1.4,.45),
       'VAON TP_SCL TP_SDA GND V33 SDA SCL V33','VCCA =SCLA =SDAA GND <EN =SDAB =SCLB VCCB','F',0,'A always on. B off with host. Check VOL against host and U12. No parallel FPC supplies.')
 rc('C147','100n',65.23,15.1,'VAON')
 rc('C148','100n',69.72,15.1,'V33')
 rc('R145','4k7',63.36,16.5,'TP_SCL','VAON',2)
 rc('R146','4k7',63.36,17.6,'TP_SDA','VAON',2)
 s.add('Q2','BSS138W-7-F','SOT323',59.5,17.68,(2.1,2.1,1.1),[pad(1,-.95,-.65,.9,.45),pad(2,-.95,.65,.9,.45),pad(3,.95,0,.9,.45)],
       'TP_RST_H GND TP_RST','G S D','F',0,'Host drives high to assert active-low reset. No DC path to a sleeping host.')
 rc('R147','100k',56.92,17.14,'TP_RST_H')
 # Reader supply. I2C pullups on the reader ONLY. VEN defaults off.
 s.sec=P['U3']['sec']
 s.add('J9','53261-0671','PicoBlade6',33.12,7.16,(12.65,4.2,3.7),
       [pad(i+1,1.25*(i-2.5),-2.9,.8,1.6) for i in range(6)]+[pad('MP1',-5.675,0,2.1,3),pad('MP2',5.675,0,2.1,3)],
       dict(enumerate('GND V_NFC N_RST N_IRQ N_SCL N_SDA'.split(),1),MP1='-',MP2='-'),
       dict(enumerate('GND VCC VEN IRQ SCL SDA'.split(),1),MP1='HOLD1',MP2='HOLD2'),'B',2,
       'H07 Molex 15134-0602 reversed 1:6. PN7160 MINI V1 I2C. Verify continuity and orientation unpowered.')
 s.add('U17','TPS610995DRVR','DRV6',29.74,12.04,(2,2,.8),so(6,.65,1.95,.45,.30)+[pad(7,0,0,1,1.6)],
       'GND V_NFC GND N_PWR_EN LX_N SYS GND','GND >VOUT FB <EN SW VIN EP','F',0,'3.6 V NFC, input pass-through at high SYS. FB to GND. Verify startup with VEN low.')
 s.add('L6','DFE201610E-2R2M=P2','DFE201610',33.12,11.84,(2,1.6,1),pair(1.65,.85,1.65),
       'LX_N SYS','','F',0,'2.2uH shielded. Confirm saturation and pad geometry.')
 rc('C145','10u 10V',33.16,10.02,'SYS','GND',2,'0603')
 rc('C146','22u 6V3',27.22,11.6,'V_NFC','GND',3,'0603')
 rc('R148','100k',30.91,13.49,'N_PWR_EN','GND',2)
 rc('R149','100k',33.53,8.3,'N_RST')
 # Remove old CELL test spur, reroute VBUS test branch outside the NFC mounting tab.
 s.pre=[q for q in s.pre if not (q[0]=='CELL' and max(q[3],q[5])>6.31 or q[0]=='VBUS' and q[2]>36 and max(q[3],q[5])>4.11)]
 s.link('VBUS',1,.36,(39.40,4.10),(38.78,4.72),(37.92,4.72),(37.43,5.21),(37.43,10.43),(37.50,10.5))
 net('C40',1,'VAON')
 s.link('CELL',1,.25,(46.65,1.28),(46.65,3.1),(47.45,3.9))
 s.link('GND',0,.20,(28.765,12.69),(29.74,12.69),(29.74,12.04))
 s.link('V_NFC',0,.32,(28.765,12.04),(28.18,12.04),(27.845,12.375),(27.22,12.375))
 s.link('GND',0,.29,(27.22,10.825),(27.785,11.39),(28.765,11.39),(29.74,11.39),(29.74,12.04))
 s.link('SYS',0,.32,(33.945,11.84),(33.945,10.02))
 s.link('SYS',0,.28,(33.945,10.745),(31.36,10.745),(30.715,11.39))
 s.link('GND',0,.17,(30.42,13.49),(29.74,12.81),(29.74,12.04))
 # Keep the nylon rim and the M2 screw clear without countersinking either part.
 move('Q1',33.5,6.4)
 move('R149',34.43,8.50)
 move('U11',24.61,6.18)
 move('C141',40.24,6.29)
 for r,x in [('R10',21.86),('R11',22.62),('C14',23.38)]:
  P[r].update(side='B',x=x,y=1.64,p=rot(pair(.98,.54,.58),1,True),w=.52,h=1)
 move('C142',40.24,5.25)
 s.link('SD3',1,.16,(23,9.51),(27,9.51))
