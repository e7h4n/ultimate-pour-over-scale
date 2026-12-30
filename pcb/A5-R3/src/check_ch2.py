"""Check the four horizontal parts and TP40 directly in the saved KiCad 9 PCB."""
import csv
import json
from pathlib import Path
import pcbnew as pcb

base = Path(__file__).resolve().parents[1]
brd = pcb.LoadBoard(str(base/'Main/Main.kicad_pcb'))
fps = {f.GetReference(): f for f in brd.GetFootprints()}
parts = json.loads((base/'Main/layout.json').read_text())['parts']
unit = 1000000

def center(p):
    v = p.GetPosition()
    return (v.x - 60*unit, v.y - 60*unit)

# Net names are listed in order of increasing local X (right to left
# in the bottom view). Keep the supply capacitor on the bead input.
spec = {'R86':('GND','A_PD'), 'C90':('V33','GND'),
        'C91':('GND','AV3'), 'FB3':('AV3','V33'), 'TP40':('AV3',)}
rows = [['ref','face','x mm','y mm','pad axis','pad pitch mm','nets in increasing board X']]
for ref, nets in spec.items():
    fp = fps[ref]
    assert fp.GetLayer() == pcb.B_Cu, ref
    x,y = center(fp)
    assert (x,y) == tuple(round(parts[ref][k]*unit) for k in ('x','y')),ref
    pads = sorted(fp.Pads(),key=lambda p:center(p)[0])
    assert tuple(p.GetNetname().lstrip('/') for p in pads)==nets,ref
    assert all(center(p)[1]==y and p.IsOnLayer(pcb.B_Cu) and not p.IsOnLayer(pcb.F_Cu) for p in pads)
    left,right = center(pads[0])[0],center(pads[-1])[0]
    assert left+right==2*x
    if len(pads)>1:
        assert left<x<right and parts[ref]['w']>parts[ref]['h']
        assert right-left==(980000 if ref in ['R86','C90'] else 1550000)
    rows.append([ref,'B',x/unit,y/unit,'horizontal' if len(pads)>1 else 'point',(right-left)/unit,' '.join(nets)])
a,b,c,d,t = [center(fps[name]) for name in spec]
assert a[0]==b[0] and c[0]==d[0] and a[1]==c[1] and b[1]==d[1]
assert a[0]-c[0] == c[0]-t[0] == 2600000
assert b[1]-a[1]==1600000 and a[1]+b[1]==2*t[1]
assert a[0]+c[0] == 2*center(fps['U14'])[0]
with (base/'Firmware/Probe.csv').open(encoding='utf-8-sig') as file:
    point, = [r for r in csv.DictReader(file) if r['Point']=='TP40']
    assert point['Signal']=='AV3' and point['side']=='B'
    assert round(float(point['X_mm'])*unit) == t[0]-37400000
    assert round(float(point['Y_mm'])*unit) == -t[1]-105300000
assert brd.GetCopperLayerCount()==4
with (base/'Checks/ch2.csv').open('w',encoding='utf-8-sig',newline='') as file:
    csv.writer(file).writerows(rows)
print('CH2: four horizontal parts, 2.60 x 1.60 mm array centred on U14, TP40 and probe table match.')
