"""Review the reader rail and harness independently of the PCB generator.
Run from audit.py, or as a standalone script. No simulation of the RF field.
"""
import csv
from hashlib import sha256
import json
from pathlib import Path
import struct
from xml.etree import ElementTree as ET
import zlib

E = Path(__file__).resolve().parents[1]
D = E.parent
R = D.parents[1]
B = R / 'bom/A5-R3'

def rows(path):
    with path.open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))

def write(name, fields, results):
    with (E / 'data' / name).open('w', encoding='utf-8-sig', newline='') as f:
        csv.writer(f, lineterminator='\n').writerows([fields, *results])

def check():
    netlist = ET.parse(D / 'Checks/Main.xml')
    nets = {f"{p.get('ref')}.{p.get('pin')}": n.get('name').lstrip('/')
            for n in netlist.findall('./nets/net') for p in n.findall('node')}
    expected = {
        'U17': ['GND', 'V_NFC', 'GND', 'N_PWR_EN', 'LX_N', 'SYS', 'GND'],
        'J9': ['GND', 'V_NFC', 'N_RST', 'N_IRQ', 'N_SCL', 'N_SDA'],
        'L6': ['LX_N', 'SYS'], 'C145': ['SYS', 'GND'], 'C146': ['V_NFC', 'GND'],
        'R148': ['N_PWR_EN', 'GND'], 'R149': ['N_RST', 'GND']
    }
    for r, connections in expected.items():
        for p, net in enumerate(connections, 1):
            assert nets[f'{r}.{p}'] == net, (r, p, net)
    for p, net in {23:'N_PWR_EN',55:'N_IRQ',56:'N_RST',61:'N_SDA',63:'N_SCL'}.items():
        assert nets[f'U1.{p}'] == net
    assert {p for p, n in nets.items() if n == 'V_NFC'} == {'C146.1', 'J9.2', 'U17.2'}
    values = {p.get('ref'): p.findtext('value') for p in netlist.findall('./components/comp')}
    main = {ref: row for row in rows(B/'BOM.csv') if row['板']=='Main' for ref in row['位号'].split()}
    nfc = {x['位置']: x['型号或规格'] for x in rows(B/'NFC.csv')}
    for item in expected:
        assert values[item] == main[item]['值或规格'], (item, values[item])
        assert main[item]['候选料号或选型约束'] == nfc[item], item
    assert [values[k] for k in ('U17','L6','C145','C146')] == [
        'TPS610995DRVR','DFE201610E-2R2M=P2','10u 10V','22u 6V3']
    assert nfc['H07']=='15134-0602' and nfc['NFC1']=='PN7160_MINI_I2C'
    cable = {x['线号']:x for x in rows(B/'Harness.csv') if x['线号'].startswith('H07.')}
    checklist = rows(D/'Checks/H07.csv')
    assert len(cable)==len(checklist)==6
    # ELECHOUSE MINI V1 white dot = 1. Molex 15134-0602 A1 to B6.
    for b, function in enumerate(['SDA','SCL','IRQ','VEN','VCC','GND'],1):
        a = 7-b
        x = cable[f'H07.{a}']
        assert x['主板 B 面']==f'J9.{a}' and x['远端']==f'MINI.{b} {function}'
        assert '15134-0602' in x['配套插头或线材候选']
        assert x['网络']==nets[f'J9.{a}']
        assert list(checklist[b-1].values()) == [str(a),str(b),function,x['网络']]
    print('NFC XML netlist, BOM, FB-to-ground and 6 reversed harness paths match.')
    catalog = rows(R/'assets/flavor/catalog.csv')
    index = rows(D/'NFC/index.csv')
    assert len(catalog)==len(index)==len(list((D/'NFC').glob('*.ndef')))==73
    seen = set()
    for n, (entry, asset) in enumerate(zip(index,catalog),1):
        code = f'F35:{n:02d}'
        assert entry['NDEF Text (en)']==code and entry['asset']==asset['资产ID']
        assert (D/'NFC'/entry['NDEF file']).read_bytes()==bytes.fromhex('d101095402656e')+code.encode()
        layer = R/'assets/flavor/p4x_bgra8888_zlib'/(entry['asset']+'.p4a.zlib')
        data = zlib.decompress(layer.read_bytes())
        assert data[:6]==b'P4FA\x01\x01'
        assert struct.unpack_from('<HH',data,8)==(int(entry['BGRA width']),int(entry['height']))
        digest = sha256(data).hexdigest()
        assert digest == entry['P4FA SHA256']
        seen.add(digest)
    assert len(seen)==73
    print('NFC 73/73 complete NDEF messages match unique local P4FA images.')

def power():
    # TI SLVSD88M sections 6.5 and 8.2.2 equations 2 and 4. Boost, steady state only.
    # 350 mA ripple is a sensitivity input, not a published 3.6 V maximum.
    boost=[]
    for vin in (3.0,3.2,3.45):
        for efficiency in (.75,.85):
            for ripple in (.35,.45):
                maxout=vin*(.8-ripple/2)*efficiency/3.67
                peak=3.67*.3/(vin*efficiency)+ripple/2
                boost.append([vin,efficiency,int(ripple*1000),round(maxout*1000,2),
                              round(peak*1000,2),round((maxout-.300)*1000,2)])
    write('reader-boost.csv',['IC Vin V','assumed efficiency','assumed ripple mA',
          'estimated Iout limit mA','peak mA at 300 mA','estimated headroom mA'],boost)
    # IR drops from filled copper. Ground delta is relative to U17, not U8.
    v = json.loads((E/'data/dc/nfcOut100.json').read_text())
    g = json.loads((E/'data/dc/gndreader.json').read_text())
    assert v['net'].lstrip('/')=='V_NFC' and v['load_A']['J9.2']==g['load_A']['J9.1']==.3
    plus=max(v['delta_mV']['J9.2'])
    minus=abs(max(g['delta_mV']['J9.1'])-max(g['delta_mV']['U17.1']))
    results=[]
    for wire in (.25,.32):
        for contact in (20,50,100):
            vwire=.3*2*.158*wire*1000
            vcontact=.3*4*contact
            mv=3530-plus-minus-vwire-vcontact
            results.append([wire,contact,round(plus,3),round(minus,3),round(vwire,3),
                            round(vcontact,3),round(mv,2),round(mv-3300,2)])
    write('reader-cable.csv',['assumed wire ohm/m','assumed mOhm per mated end',
        'PCB positive mV','PCB return delta mV','wire pair mV','4 end losses mV',
        'estimated module mV','above 3300 mV'],results)
    print('Reader steady-state scenarios only. Estimated minimum headroom in sweep',
          min(r[-1] for r in boost),'mA,',min(r[-1] for r in results),'mV')

if __name__ == '__main__':
    check()
    power()
