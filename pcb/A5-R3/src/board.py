"""Float 35 A5 4L engineering build. Coordinates are mm from the upper left on F.
The embedded baseline contains untouched A4 symbols, pin maps, and placement.
Keep new electrical changes here so they are auditable without upstream access.
"""
from eda import *
from thermal import split_lands
H01='GND VBUS GND USB_DP USB_DM KEY_N'.split()
def sh(s,ref,x,y,nets,side,a,desc):
 N=len(nets)
 p=[pad(i+1,i-(N-1)/2,-2.45,.60,1.55) for i in range(N)]
 for i,u in enumerate([-1,1]):p.append(pad('MP'+str(i+1),u*((N-1)/2+1.3),1.425,1.2,1.8))
 s.add(ref,'SM%02dB-SRSS-TB'%N,'SH%02d'%N,x,y,(N+2,4.25,2.95),p,dict(enumerate(nets,1),MP1='-',MP2='-'),dict(enumerate(nets,1),MP1='HOLD1',MP2='HOLD2'),side,a,desc)
def p4(s):
 P=s.parts
 split_lands(P)
 P["U1"]["desc"] = "v3.x only. Segmented EP stencil, masked thermal vias. Confirm ink plugging with fab."
 # Move the two inherited ground vias out of the exposed lands.
 for q in s.pre:
  if q[:2] == ["GND", -1]:
   target = {(56.6, 25.65): 57.075, (55, 27.4): 54.525}.get(tuple(q[2:4]))
   if target is not None:
    q[2] = q[4] = target
 # Open a wide CELL escape between the charger pins and the ILIM resistor.
 P["R2"]["x"] = 44.45
 # Match both SDIO buses on the populated point-to-point paths.
 # Move the TF clock series resistor to remove the long return around the socket.
 P['R63'].update(x=29.94,y=24.29)
 P['R58'].update(x=48.995,y=20.035)
 # Keep the flash pull-up at the flash. Open a wide HP trunk between the bypass lands.
 P['R57'].update(x=48.61,y=19.61,p=pair(.98,.54,.58),side='F')
 P['C74']['y']=18.22
 P['C51'].update(x=44.60,y=19.76)
 s.sec=P['J2']['sec']
 for r in ['J2','J6','J3','J7','TP16','TP17']:del P[r]
 sh(s,'J2',10.25,2.65,H01,'B',2,'H01 stock 1:1 6-way JST SH to rear. Pin 1 at low X. 5 V sink and native USB FS.')
 # PH side entry. Origin at plastic centre, contact row 2.45 mm toward board interior.
 ph=[pad(i+1,-2+2*i,-2.45,1.2,1.75,.75) for i in range(3)]
 s.add('J3','S3B-PH-K','PH03',78.05,3.63,(7.9,7.60,6.1),ph,'BAT PACK_TS GND','BAT TS GND','B',2,
       'H02 protected 1S only. PHR-3, verify pack polarity, wire rating and trimmed solder tails under display.')
 p=[pad(1,-.6,-2.145,.6,.85),pad(2,.6,-2.145,.6,.85),pad('MP1',-1.75,1.63,.7,.8),pad('MP2',1.75,1.63,.7,.8)]
 s.add('J6','78171-0002','PicoEZ2',16.90,2.40,(4.2,4.5,1.8),p,dict({1:'NTC',2:'GND'},MP1='-',MP2='-'),dict({1:'BEAM',2:'GND'},MP1='HOLD1',MP2='HOLD2'),'B',2,
       'H05, 10k SPMM beam sensor. Polarised mating pigtail. Separate from battery TS. Verify actual leads before termination.')
 sh(s,'J7',80.75,17.65,['SPK_N','SPK_P'],'B',1,'H06 BTL speaker only. Entry toward -X below C6. Neither pole is ground.')
 P['C93'].update(x=20.66,y=2.00)
 P['R80']['x']=19.99
 P['C83'].update(x=73.35,y=2.48)
 P['C84']['x']=73.68
 P['C92']['x']=22.11
 # Keep the first differential RC network behind the In1 reference plane.
 # Symmetric 0402 lands on F, directly opposite U13.11 and U13.12.
 for ref,x,y,rotation in [('R82',7.61,8.26,0), ('R83',7.61,6.94,0),
                           ('C101',9.22,7.60,3), ('C102',10.04,8.58,1),
                           ('C103',10.04,6.62,3)]:
  w,h=(.52,1) if rotation%2 else (1,.52)
  P[ref].update(x=x,y=y,w=w,h=h,side='F',p=rot(pair(.98,.54,.58),rotation,False))
 for i in range(5):P['TP'+str(i+20)].update(x=85.0,y=5.50+1.63*i)
 for i,k in enumerate(['BOOT','PU']):
  s.sec=P['U1']['sec']
  s.add('SW'+str(i+2),'B3U-1000P','B3U',53.8+i*5.4,30.0,(3,2.5,1.6),pair(3.4,.9,1.7),[k,'GND'],[k,'GND'],'B',0,'Normally open service switch. '+('Hold BOOT low while releasing reset.' if not i else 'Assert CHIP_PU low to reset P4.'))
 # Native USB Serial/JTAG, not the dedicated high-speed OTG pads.
 for r,x,net in [('R141',46.30,'DP'),('R142',47.30,'DM')]:
  s.rc(r,'22R 1%',x,28.7,'DBG_'+net,'USB_'+net,a=3,side='F',desc='P4 USB FS series termination. Confirm with stackup and eye test.')
 def via(n,x,y):s.pre.append([n,-1,x,y,x,y,.38])
 for n,a,b in [('DBG_DM',(46.9,30.225),(47.50,30.225)),('DBG_DP',(46.375,30.75),(46.375,31.35))]:
  s.link(n,1,.12,a,b);via(n,*b)
 s.link('DBG_DM',0,.12,(47.5,30.225),(47.5,29.39),(47.3,29.19))
 s.link('DBG_DP',0,.12,(46.375,31.35),(46.375,29.265),(46.3,29.19))
 # Matched straight corridor on F over In1. Copper lengths reported separately.
 for n,x,y in [('USB_DP',10.75,4.05),('USB_DM',11.75,3.19761)]:
  s.link(n,1,.12,(x,5.10),(x,y));via(n,x,y)
 s.link('USB_DP',0,.12,(10.75,4.05),(11.15,4.45),(16.00,4.45),(37.80,26.25),(44.94,26.25),(46.30,27.61),(46.30,28.21))
 s.link('USB_DM',0,.12,(11.75,3.19761),(12.70239,4.15),(16.12426,4.15),(37.92426,25.95),(45.06426,25.95),(46.67,27.55574),(47.02,27.55574),(47.30,27.83574),(47.30,28.21))
 # Short UART0 and BOOT service branches. These keep clear of SD/MMC and SPI.
 P['TP13'].update(x=56.30,y=28.08)
 P['TP35'].update(x=33.60,y=31.00)
 for r,x in [('TP14',40.94),('TP15',39.9)]:
  P[r].update(x=x,y=31.79,w=.72,h=.72,p=[pad(1,0,0,.72,.72)])
 for k,l,*a in csv.reader(open(src/'base/power.csv')):
  s.pre.append([k,int(l),*map(float,a)])
 # Battery input and fused USB feed are explicit wide traces. THT J3 connects F directly.
 s.link('BAT',1,.62,(58.05,3.2),(58.05,3.35),(58.85,4.15),(58.85,4.22))
 via('BAT',58.85,4.22)
 s.link('BAT',0,.80,(58.85,4.15),(59.80,3.2),(73.17,3.2),(76.05,6.08))
 s.link('VBUS',1,.45,(8.75,5.1),(8.75,3.70))
 s.via('VBUS',8.75,3.70)
 s.link('VBUS',0,.50,(8.75,3.7),(10.40,2.05),(21.95,2.05),(24.80,4.90),(27.00,4.90),(29.50,2.40),(38.45,2.40),(39.70,3.65),(40.35,3.65))
 via('VBUS',40.35,3.65)
 s.link('VBUS',1,.45,(41.25,3.65),(40.35,3.65))
 s.link('VBUS',0,.45,(39.70,3.65),(39.40,3.95),(39.40,4.10))
 via('VBUS',39.40,4.10)
 s.link('VBUS',1,.45,(39.40,4.10),(39.40,4.9),(39.40,5.10),(38.85,5.65),(37.50,5.65),(37.50,10.5))
 for k,l,*a in csv.reader(open(src/'base/osc.csv')):
  s.pre.append([k,int(l),*map(float,a)])
 for x,y in [(48.,21.),(49.,21.),(49.60,26.78),(50.80,26.93),(51.70,25.625)]:
  via('GND',x,y)
 for x,y in [(42+i,25.85+j) for i in [-2.85,-.95,.95,2.85] for j in [-2.85,-.95,.95,2.85]]+[(51.8,5.45),(51.8,7.35),(42,5.1),(69.1,24.3)]:s.via('GND',x,y)
 from revision3 import apply
 apply(s)
def rear(s):
 P=s.parts;s.sec=P['J1']['sec']
 del P['J2']
 P['J1']['desc']='C165948. Sink, 5 V. USB 2.0 FS D+/D- on both orientations. SBU open, no PD.'
 P['J1']['ns'].update(A6='USB_DP',B6='USB_DP',A7='USB_DM',B7='USB_DM')
 sh(s,'J2',13.60,13.90,H01,'F',0,'H01, straight through. CC1 and CC2 terminate on rear board.')
 P['F1'].update(side='B',x=12.05,y=13.7)
 P['C1'].update(side='B',x=15.15,y=14.55)
 P['R1'].update(x=20.25)
 P['R2'].update(x=14.40)
 for i,n in enumerate(['USB_DP','USB_DM']):
  x=17.05+i*1.55
  s.add('D'+str(4+i),'TPD1E01B04DPYR','DPY',x,9.38,(.52,1.05,.44),[pad(1,0,-.35,.5,.3),pad(2,0,.35,.5,.3)],[n,'GND'],['IO','GND'],'F',0,'Low-C protection near USB-C.')
 # Join both USB plug orientations without stubs out to the main board.
 s.link('USB_DP',0,.12,(18.45,7.054),(18.45,6.23),(18.20,5.98),(17.70,5.98),(17.45,6.23),(17.45,7.054),(17.45,8.63),(17.05,9.03),(15.90,9.03),(14.10,10.83),(14.10,11.45))
 s.link('USB_DM',0,.12,(18.95,7.054),(18.95,7.95),(18.72,8.18),(18.18,8.18),(17.95,7.95),(17.95,7.054))
 s.link('USB_DM',0,.12,(18.6,8.18),(18.6,9.03),(18.06,9.57),(18.06,9.94),(17.68,10.32),(15.66,10.32),(15.10,10.88),(15.10,11.45))
def make(name):
 s=Board(name);d=json.load(open(src/'base'/(name+'.json')));del d['dir'];s.__dict__.update(d)
 s.layers=['F.Cu','B.Cu','In2.Cu','In1.Cu']  # CSV internal order, both boards have 4 Cu layers.
 s.plane=['GND']
 order=list(s.parts)
 (p4 if s.main else rear)(s)
 seq=list(dict.fromkeys([r['sec'] for r in s.parts.values()]))
 s.parts=dict(sorted(s.parts.items(),key=lambda t:(seq.index(t[1]['sec']),order.index(t[0]) if t[0] in order else 999)))
 active={'-'}
 for r,d in s.parts.items():
  for i,k in d['ns'].items():
   if k=='-':
    lbl=d['pn'].get(i,'').lstrip('<>=!')
    k='unconnected-('+r+'-'+(lbl+'-' if lbl else '')+'Pad'+i+')'
   active.add(k)
 s.nets={n:i for i,n in enumerate([k for k in s.nets if k in active]+sorted(active-s.nets.keys()))}
 assert all(q[0] in s.nets for q in s.pre)
 return s
if __name__=='__main__':
 raise SystemExit('Use bash src/rebuild.sh in a copy of the release tree')
