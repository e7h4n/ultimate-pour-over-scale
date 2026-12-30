"""Post-check KiCad outputs, solver inputs and firmware pin contracts."""
import csv, hashlib, collections, json, math, os, re
import nfc
from pathlib import Path
E=Path(__file__).resolve().parents[1]
D=E.parent
R=D.parents[1]
os.chdir(E)
def read(p):return list(csv.DictReader(p.open(encoding='utf-8-sig')))
def load(p):return json.loads(p.read_text())
def save(name,fields,data):
    with (E/'data'/name).open('w',encoding='utf-8-sig',newline='') as file:
        csv.writer(file,lineterminator='\n').writerows([fields]+data)
for f in (E/'raw').glob('stock-*.json'):
    o=load(f)
    assert o['rails']
    o['board']=str(Path('..')/Path(o['board']).parent.name/Path(o['board']).name)
    f.write_text(json.dumps(o,indent=2)+'\n')
bom=read(R/'bom/A5-R3/BOM.csv')
for board,refs,pins in [('Main',257,866),('Rear',12,48)]:
    drc=load(D/'Checks'/f'{board}-DRC.json')
    erc=load(D/'Checks'/f'{board}-ERC.json')
    assert all(len(drc[k])==0 for k in ['violations','unconnected_items','schematic_parity'])
    assert all(not s['violations'] for s in erc['sheets'])
    refs1=collections.Counter(i for x in bom if x['板']==board for i in x['位号'].split())
    references={x['Ref']:x for x in read(D/board/'BOM.csv')}
    assert len(refs1)==refs==len(references) and max(refs1.values())==1 and set(refs1)==references.keys()
    for x in bom:
        if x['板']!=board:continue
        assert len(x['位号'].split())==int(x['数量'])
        for i in x['位号'].split():assert references[i]['Land']==x['封装'],(board,i)
    pcb=(D/board/(board+'.kicad_pcb')).read_text()
    shapes=re.findall(r'Bodies/(.*?)"',pcb)
    for x in shapes:assert (D/board/'Bodies'/x).is_file()
    bodies={name.split('_',1)[0] for name in shapes}
    assert len(bodies)==len(shapes)==(215 if board=='Main' else 12)
    if board=='Main':
        assert 'J3' in bodies
        assert collections.Counter(references[r]['Face'] for r in bodies-{'J3'})=={'F':72,'B':142}
    # Check nominal same-face body envelopes for every populated footprint.
    placed=[]
    for ref in sorted(bodies):
        part=references[ref]
        x,y,w,h=(float(part[k]) for k in ('X','Y','W','D'))
        for other,side,u,v,a,b in placed:
            if side==part['Face']:
                assert abs(x-u)>(w+a)/2 or abs(y-v)>(h+b)/2,(board,ref,other)
        placed.append((ref,part['Face'],x,y,w,h))
    row=next(x for x in read(D/'Checks/physical.csv') if x['Board']==board)
    assert int(row['sch_pins'])==pins and int(row['layers'])==4 and row['check']=='match'
    assert not int(row['via_centers_in_pads']) and not int(row['near_screw'])
    print(board,'BOM refs',refs,'logical pins',pins,'3D models',len(shapes),'KiCad passes')
main={i['Ref']:i['Value / MPN'] for i in read(D/'Main/BOM.csv')}
assert main['R6']=='470k' and main['R7']=='68k' and 'R81' not in main and 'TP41' not in main
assert all(main[f'R{x}'].startswith('DNP') for x in [31,32,*range(121,127),*range(131,137)])
assert all(main[f'R{x}']=='100R 0.1%' for x in range(82,86))
assert main['C101']==main['C109']=='100n'
assert all(main[f'C{x}']=='1n C0G' for x in (102,103,110,111))
assert main['J9']=='53261-0671' and main['U17']=='TPS610995DRVR'
pins={f"{i['Ref']}.{i['Pad']}":i['Net'] for i in read(D/'Main/Pins.csv')}
for k,v in {'U3.3':'VAON','J1.11':'VAON','U9.12':'P4_EN','U16.6':'RUN','U17.6':'SYS','U3.12':'TP_INT','U3.13':'P4_EN','U3.19':'OFF_OK','U1.64':'OFF_OK','U12.2':'-','U19.3':'V33'}.items():assert pins[k]==v
for index,net in enumerate(['N_SDA','N_SCL','N_IRQ','N_RST','V_NFC','GND'],1):
    assert pins[f'J9.{7-index}']==net
assert len(read(D/'Checks/H07.csv'))==6
assert len(read(D/'Checks/thermal.csv'))==7
assert min(float(x[4])for x in list(csv.reader((D/'Checks/plots.csv').open()))[1:])>=.1-2e-6
assert not any(x['clashes'] for x in read(D/'Checks/assembly.csv'))
for x in read(D/'Checks/loom.csv'): assert float(x['length mm'])=={'RF':100.,'H07':150.}[x['name']]
gpio={v['Net']:int(v['GPIO']) for v in read(D/'Firmware/P4-GPIO.csv') if v['Net']!='-'}
gpio.update(C6_TP_INT=0,C6_P4_EN=1,C6_OFF_OK=14,C6_UART_TX=3,C6_UART_RX=2)
definitions=re.findall(r'^#define F33_(\w+) (\d+)$',(D/'Firmware/f33_pins.h').read_text(),re.M)
header={name:int(n) for name,n in definitions}
assert gpio==header,(gpio.items()^header.items())
assert '#include "f33_pins.h"' in (D/'Firmware/scale_port.h').read_text()
def routes(p):
    out=collections.defaultdict(collections.Counter)
    for net,layer,*points in list(csv.reader(p.open()))[1:]:
        out[net][(int(layer),*map(float,points))]+=1
    return out
b=routes(D/'Main/Copper.csv')
keep=['USB_DP','USB_DM','DBG_DP','DBG_DM','CK_N','CK_P','D0_N','D0_P','INP1','INN1','INP2','INN2','HP']
for net in ['TF','RAD']:keep.extend([net+suffix for suffix in ['0','1','2','3','_CLK','_SCK','_CMD']])
signatures=read(E/'data/critical.csv')
assert [x['net'] for x in signatures]==keep
for entry in signatures:
    k=entry['net']
    points=sorted(b[k].elements())
    assert len(points)==int(entry['features']) and points,k
    digest=hashlib.sha256(json.dumps(points,separators=(',',':')).encode()).hexdigest()
    assert digest==entry['sha256'],k
print('Verified R3 critical net geometry',len(keep))
q=[]
for args in ['reader','radio','usbquiet','hp','usb','bat','v33']:
    s=load(E/'data/dc'/('gnd'+args+'.json'))
    v={k:max(x)for k,x in s['delta_mV'].items()}
    for ch,rc,nt in [(1,122,'NT1.1'),(2,132,'NT3.1')]:
        for pin in [rc,rc+3]:
            rr=f'R{pin}.2'
            q.append([args,ch,rr,nt,round((v[rr]-v[nt])*1000,4)])
save('return_error.csv',['case','channel','possible E-','REFN net tie','delta uV'],q)
rows=[]
for n in ['HP25','HPWarm','aon100','readerSeparated100','nfcIn100','nfcOut100','v33160']:
    m=load(E/'data/dc'/(n+'.json'))
    for pin,vals in m['delta_mV'].items():
        if pin!=m['src']:rows.append([n,m['net'],m['temp_C'],m['src'],pin,round(m['load_A'].get(pin,0),5),round(max(vals),6)])
save('supply.csv',['case','net','copper deg C','source','test pin','load at pin A','drop mV'],rows)
rows=[]
for option, offset in [('A',2),('B',5)]:
    model=load(E/'data/dc'/f'bridge-return-{option}.json')
    assert not model['warnings']
    volts=model['delta_mV']
    for ch in (1,2):
        pin=f'R{110+10*ch+offset}.2'
        tie=f'NT{2*ch-1}.1'
        rows.append([option,ch,pin,tie,round((max(volts[pin])-max(volts[tie]))*1000,6)])
save('loaded-bridge.csv',['pinout','channel','E-','REFN net tie','delta uV'],rows)
for table,count in [('adc_inputs',8), ('adc_spacing',8), ('socket',12), ('bead',4), ('edges',15)]:
    assert len(read(E/'data'/f'{table}.csv'))==count,table
rear=[]
for label in ('busR','vbusR','gndR'):
    model=load(E/'data/dc'/f'{label}.json')
    assert not model['warnings'] and sum(model['load_A'].values())==.5
    pin,=model['load_A']
    rear.append([model['net'],model['src'],pin,.5,round(max(model['delta_mV'][pin]),6)])
save('rear.csv',['net','source','test pin','load A','drop mV'],rear)
bias=[list(map(float,l.split()))for l in Path('data/bias.txt').read_text().splitlines()[1:]]
assert len(bias)==13
for voltage,load_ua,off in bias:
    assert math.isclose(load_ua,voltage*1e6*(1/470e3+1/68e3),rel_tol=1e-7)
    assert off<.4
print('13 ngspice sweeps cross-checked, 3.7 V resistor loads (uA)',bias[5][1])
si=[x for x in read(E/'data/sdio.csv')if x['layout']=='Main']
assert len(si)==288 and all(x['crossings']=='1'for x in si)
for case in ['quick','quick35','quick50','mid','slow']:
    sub=[x for x in si if x['case']==case]
    print(case,'minimum and maximum in ideal line model (V)',round(min(float(x['min_V'])for x in sub),4),round(max(float(x['max_V'])for x in sub),4))
nfc.check()
nfc.power()
print('Host evidence only. Physical gates remain open.')
