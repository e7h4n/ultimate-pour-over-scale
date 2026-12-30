"""Verify A5 point-to-point contracts in addition to KiCad parity and physical pad checks."""
import csv, json, math
from pathlib import Path
def get(path):
 with open(path,encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def write(path,rows):
 with open(path,'w',encoding='utf-8-sig')as f:csv.writer(f).writerows(rows)
def record(msg):
 print(msg)
 log.append(msg)
log=[]
changes={'C40.1': 'VAON', 'C82.1': 'VAON', 'C83.1': 'VAON', 'J1.11': 'VAON', 'J1.3': 'TP_SDA', 'J1.5': 'TP_SCL', 'R10.1': 'V_MON', 'R38.2': 'VAON', 'R43.2': 'VAON', 'R60.2': 'VAON', 'R61.2': 'VAON', 'R62.2': 'VAON', 'U1.23': 'N_PWR_EN', 'U1.24': 'TP_RST_H', 'U1.64': 'OFF_OK', 'U12.2': '-', 'U3.12': 'TP_INT', 'U3.13': 'P4_EN', 'U3.19': 'OFF_OK', 'U3.3': 'VAON', 'U9.12': 'P4_EN'}
for b in ('Main','Rear'):
 path=Path('Checks')/(b+'.xml')
 path.write_text(path.read_text().replace(str(Path.cwd())+'/', ''))
 x=json.load(open('src/base/'+b+'.json'));y=json.load(open(b+'/layout.json'))
 assert x['edges']==y['edges'] and (x['W'],x['H'])==(y['W'],y['H'])
 a=x['parts'];z=y['parts']
 assert set(a)-set(z)==({'TP16','TP17','R81','TP41'} if b=='Main'else set())
 assert set(z)-set(a)==({'C141', 'C142', 'C143', 'C144', 'C145', 'C146', 'C147', 'C148', 'C149', 'L5', 'L6', 'Q2', 'R141', 'R142', 'R143', 'R144', 'R145', 'R146', 'R147', 'R148', 'R149', 'SW2', 'SW3', 'U16', 'U17', 'U18', 'U19'} if b=='Main'else {'D4','D5'})
 count=0
 for r in a.keys() & z.keys():
  for i,n in a[r]['ns'].items():
   if r=='J2' or (b=='Rear' and r=='J1' and i in ('A6','A7','B6','B7')): continue
   if b=='Main' and r=='J9':continue
   if b=='Main' and r+'.'+i in changes:
    assert z[r]['ns'][i]==changes[r+'.'+i]
    continue
   assert z[r]['ns'][i]==n,(r,i,n)
   count+=1
 record('%s: outline/slots preserved; %d retained pin nets match baseline.'%(b,count))
m=get('Main/Pins.csv');r=get('Rear/Pins.csv')
D={b:{v['Ref']+'.'+v['Pad']:v['Net']for v in rows if v['Pad']}for b,rows in [('Main',m),('Rear',r)]}
V={b:{v['Ref']:v['Value / MPN']for v in get(b+'/BOM.csv')} for b in D}
results=[['board','node','expected','actual']]
def check(b,net,refs):
 for ref in refs.split():
  got=D[b][ref];assert got==net,(b,ref,net,got)
  results.append([b,ref,net,got])
for b in D:
 for i,n in enumerate('GND VBUS GND USB_DP USB_DM KEY_N'.split(),1):check(b,n,'J2.'+str(i))
 assert V[b]['J2']=='SM06B-SRSS-TB'
rear={'USB_DP':'J1.A6 J1.B6 D4.1','USB_DM':'J1.A7 J1.B7 D5.1','CC1':'J1.A5 R1.2','CC2':'J1.B5 R2.2',
 'GND':'J1.A1B12 J1.B1A12 R1.1 R2.1 D4.2 D5.2 SW1.4','KEY_N':'SW1.2','BUS':'J1.A4B9 J1.B4A9 F1.1','VBUS':'F1.2','-':'J1.A8 J1.B8'}
main={'USB_DP':'R141.2','USB_DM':'R142.2','DBG_DP':'R141.1 U1.53','DBG_DM':'R142.1 U1.52','-':'U1.49 U1.50',
 'V33':'R54.2 R55.2 R56.2 TP11.1','BOOT':'U1.66 R55.1 SW2.1 TP13.1','STRAP':'U1.68 R56.1','PU':'U1.103 R54.1 C76.1 SW3.1 TP12.1',
 'GND':'J3.3 J6.2 TP10.1 SW2.2 SW3.2 C76.2 C93.2 U8.5','VBUS':'U8.13 TP32.1','SYS':'U8.6 R6.2 Q1.2','KEY_N':'Q1.1 R6.1','RUN':'Q1.3 U16.6 R7.1',
 'P4_TX':'U1.69 TP14.1','P4_RX':'U1.70 TP15.1','LINK_TX':'U1.94 U3.5','LINK_RX':'U1.95 U3.6',
 'PACK_TS':'J3.2 U8.1','BAT':'J3.1 F2.1','CELL':'F2.2 U8.2 U8.3',
 'T_EX':'U1.25 R80.1 U12.5','NTC':'U12.4 R80.2 C93.1 J6.1','SPK_N':'J7.1','SPK_P':'J7.2'}
for n,l in {
 'P4_EN':'U3.13 U9.12 R143.1','OFF_OK':'U1.64 U3.19 R144.1',
 'VAON':'U16.1 U16.10 U3.3 J1.11 C40.1 R38.2 R43.2 R60.2 R61.2 R62.2 C82.1 C83.1 U18.1 R145.2 R146.2',
 'TP_INT':'J1.9 U3.12 R43.1','TP_RST_H':'U1.24 Q2.1 R147.1','TP_RST':'J1.7 Q2.3 R38.1',
 'TP_SCL':'J1.5 U18.2 R145.1','TP_SDA':'J1.3 U18.3 R146.1',
 'SCL':'U1.8 U12.10 U18.7','SDA':'U1.7 U12.9 U18.6',
 'V33':'U18.5 U18.8 U19.3 U9.4 U9.5 R71.2 R72.2 R73.2 R74.2 R75.2',
 'SYS':'U16.5 U16.8 U19.1 L6.2 U17.6 Q1.2','GND':'R143.2 R144.2 R147.2 R148.2 R149.2 U17.3',
 'V_MON':'R10.1 U19.5 U19.6','VSENSE':'U12.6 R10.2 R11.1 C14.1','-':'U12.2',
 'N_PWR_EN':'U1.23 U17.4 R148.1','V_NFC':'U17.2 C146.1 J9.2','N_RST':'U1.56 R149.1',
 'N_IRQ':'U1.55','N_SDA':'U1.61','N_SCL':'U1.63','TF_EN':'U1.97 U11.3 R76.1'
}.items(): check('Main',n,l)
assert {k for k,v in D['Main'].items() if v=='C6_EN'}=={'TP21.1','U3.8','R60.1','C84.1'}
assert 'T_ALERT' not in D['Main'].values()
assert V['Main']['J9']=='53261-0671'
h07=[['Molex 15134-0602 end A / J9','end B / MINI','reader function','PCB net']]
for j,(pin,n) in enumerate(zip('SDA SCL IRQ VEN VCC GND'.split(),'N_SDA N_SCL N_IRQ N_RST V_NFC GND'.split()),1):
 check('Main',n,'J9.'+str(7-j))
 h07.append([7-j,j,pin,n])
write('Checks/H07.csv',h07)
for b,z in [('Main',main),('Rear',rear)]:
 for name,l in z.items():check(b,name,l)
assert V['Rear']['R1']==V['Rear']['R2']=='5k1 1%'
assert V['Rear']['D4']==V['Rear']['D5']=='TPD1E01B04DPYR'
assert V['Main']['R141']==V['Main']['R142']=='22R 1%'
assert V['Main']['R54']==V['Main']['R55']==V['Main']['R56']=='10k'
assert V['Main']['J6']=='78171-0002'
for name in ('USB_DP','USB_DM','DBG_DP','DBG_DM','PACK_TS'):
 assert sum(n==name for n in D['Main'].values())==2
assert not set(('CC1','CC2')) & set(D['Main'].values())
write('Checks/ports.csv',results)
record('%d connector and service pin checks passed, plus terminations and CC isolation.'%(len(results)-1))
rows=get('src/base/P4-GPIO.csv')
for v in rows:
 if v['GPIO'] in ('21','22','33'):
  n,st={'21':('N_PWR_EN','reader off, low'),'22':('TP_RST_H','Q2 high to reset, low for release'),'33':('OFF_OK','low until shutdown complete')}[v['GPIO']]
  v.update(Net=n,startup=st);v['U1 signal']='>IO'+v['GPIO']
 n=v['Net']
 assert D['Main']['U1.'+v['U1 pad']]==n
 v['other pads']=';'.join(k for k,net in D['Main'].items() if net==n and n!='-' and not k.startswith('U1.'))
 if n in ('DBG_DP','DBG_DM'):v['startup']='native USB Serial/JTAG, reserve PHY0'
 if n in ('LINK_TX','LINK_RX'):v['startup']='unbiased input, data on SDIO'
write('Firmware/P4-GPIO.csv',[rows[0].keys()]+[v.values()for v in rows])
write('Firmware/Probe.csv',[['Point','Signal','X_mm','Y_mm','side','Z_mm']]+[[v['Ref'],v['Net'],round(float(v['local X'])-37.4,4),round(-105.3-float(v['local Y']),4),v['Face'],15.75] for v in m if v['Ref'].startswith('TP')])
write('Firmware/C6-Pins.csv',[m[0].keys()]+[v.values()for v in m if v['Ref']=='U3'])
P=get('Main/Copper.csv')
L={}
for group in ['USB_DP DBG_DP','USB_DM DBG_DM','D0_P','D0_N','CK_P','CK_N']:
 tracks=[v for v in P if v['Net']in group.split()]
 dist=sum(math.hypot(float(v['X2'])-float(v['X']),float(v['Y2'])-float(v['Y']))for v in tracks if v['LayerIndex']!='-1')
 vias=sum(v['LayerIndex']=='-1'for v in tracks)
 assert dist>0 and vias==(2 if 'USB' in group else 1)
 L[group.split()[0]]=dist
 record('Main %s planar copper %.4f mm, via count %d. No via barrel, resistor, Rear or cable length included.'%(group,dist,vias))
for n,tol in [('USB_D',.01),('D0_',.05),('CK_',.05)]:
 delta=abs(L[n+'P']-L[n+('M' if n=='USB_D'else 'N')])
 assert delta<tol
 record(n+' planar mismatch %.4f mm'%delta)
Path('Checks/ports.txt').write_text('\n'.join(log)+'\n')
