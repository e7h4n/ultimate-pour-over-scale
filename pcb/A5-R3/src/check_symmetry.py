"""Read the saved KiCad board. Compare placement, pad geometry and ADC routing.

Use KiCad 9 pcbnew Python. Coordinates in this project start at (60, 60) mm.
Four corner capacitors are geometric reflections, not electrical substitutes.
On the other face the matched AD channels are translations, not reflections.
"""
from collections import defaultdict
import csv
import hashlib
from itertools import product
import json
from pathlib import Path

import pcbnew as pcb

base = Path(__file__).resolve().parents[1]
board = pcb.LoadBoard(str(base / 'Main/Main.kicad_pcb'))
parts = json.loads((base / 'Main/layout.json').read_text())['parts']
fps = {f.GetReference(): f for f in board.GetFootprints()}
assert len(fps) == 257 and board.GetCopperLayerCount() == 4
mm = 1000000
pitch = 12400000

def pos(point):
    return point.x - 60*mm, point.y - 60*mm

def coordinates(ref):
    f = fps[ref]
    a = parts[ref]
    xy = pos(f.GetPosition())
    assert xy == tuple(round(a[k] * mm) for k in ('x', 'y')), ref
    assert f.GetLayer() == {'F':pcb.F_Cu, 'B':pcb.B_Cu}[a['side']], ref
    return xy

def shift(a, b):
    x, y = coordinates(a)
    u, v = coordinates(b)
    assert (u-x,v-y) == (0,pitch), (a,b)
    assert all(parts[a][k] == parts[b][k] for k in ('val','pkg','side','p','w','h','z'))
    assert fps[a].GetValue() == fps[b].GetValue()
    assert fps[a].GetOrientationDegrees() == fps[b].GetOrientationDegrees()
    assert geometry(a) == geometry(b)
    return x,y,u,v

def geometry(ref):
    x, y = coordinates(ref)
    return sorted((p.GetNumber(),pos(p.GetPosition())[0]-x,pos(p.GetPosition())[1]-y,
                   p.GetSize().x,p.GetSize().y,p.GetShape(),tuple(p.GetLayerSet().Seq()),p.GetOrientationDegrees())
                  for p in fps[ref].Pads())

def net(obj):
    return obj.GetNetname().lstrip('/')

def mapnet(n):
    if n in {'GND','V33','AV3'}:
        return n
    if n == 'A1_CK':
        return 'A2_CK'
    assert n.endswith('1'), n
    return n[:-1]+'2'

shift('J4','J5')
shift('U13','U14')
for i in range(2):
    chip, jack = 'U'+str(13+i), 'J'+str(4+i)
    x,y = coordinates(chip)
    assert (x,y) == (10650000,10850000+pitch*i)
    assert coordinates(jack) == (2350000,y)
    inside = [pos(p.GetPosition())[1] for p in fps[jack].Pads() if p.GetNumber() in list('1234')]
    assert len(inside) == 4 and sum(inside) == 4*y
    assert coordinates('C'+str(104+8*i))[0] == coordinates('R'+str(87+i))[0] == 13550000
    positions = set()
    lands = set()
    for j in (0,5,6,7):
        name = 'C'+str(100+i*8+j)
        a,b = coordinates(name)
        assert parts[name]['pkg']=='0402' and parts[name]['side']=='B'
        positions.add((a-x,b-y))
        for _,dx,dy,*shape in geometry(name):
            lands.add((a-x+dx,b-y+dy,*shape))
    assert positions == set(product((-4170000,4170000),(-1950000,1950000)))
    assert len(lands) == 8
    for sx,sy in ((1,-1),(-1,1),(-1,-1)):
        assert {(sx*dx,sy*dy,*s) for dx,dy,*s in lands} == lands

pairs = [('C'+str(c),'C'+str(c+8)) for c in range(100,108)]
pairs += [('R82','R84'),('R83','R85'),('R87','R88')]
out = [['CH1','CH2','value','package','side','x1 mm','y1 mm','x2 mm','y2 mm','local dx mm','local dy mm','CH2 minus CH1 pitch error mm']]
for a,b in pairs:
    x,y,u,v = shift(a,b)
    expected = {p.GetNumber():mapnet(net(p)) for p in fps[a].Pads()}
    assert expected == {p.GetNumber():net(p) for p in fps[b].Pads()}, (a,b)
    t = parts[a]
    out.append([a,b,t['val'],t['pkg'],t['side'],x/mm,y/mm,u/mm,v/mm,(x-10650000)/mm,(y-10850000)/mm,(v-y-pitch)/mm])
assert sum(line[4]=='B' for line in out)==4

# Check the actual PCB against the reviewed route manifest. Use integer
# nanometres for the independent channel translation and reflection tests.
tracks = defaultdict(list)
for o in board.GetTracks():
    n = net(o)
    if isinstance(o,pcb.PCB_VIA):
        layer, width = -1, o.GetWidth(0)
        assert o.GetViaType() == pcb.VIATYPE_THROUGH
        if n in {'INP1','INN1','INP2','INN2'}:
            assert width == 450000 and o.GetDrillValue() == 300000
    else:
        layer, width = {0:0,2:1,6:2,4:3}[o.GetLayer()], o.GetWidth()
    tracks[n].append((layer,*pos(o.GetStart()),*pos(o.GetEnd()),width))

def transformed(items,dy,sy=1):
    return sorted((l,x,dy+sy*y,u,dy+sy*v,w) for l,x,y,u,v,w in items)

def signature(items):
    rows = sorted((l,*(c/mm for c in coords)) for l,*coords in items)
    data = json.dumps(rows, separators=(',',':')).encode()
    return len(rows),hashlib.sha256(data).hexdigest()

def manifest(path):
    with path.open(encoding='utf-8-sig') as f:
        return {r['net']:(int(r['features']),r['sha256']) for r in csv.DictReader(f)}

expected = manifest(base/'Electrical/data/critical.csv')
assert len(expected) == 27
for name, digest in expected.items():
    assert signature(tracks[name]) == digest, name
for name in ['INP','INN','CP','CN']:
    a,b = name+'1',name+'2'
    assert tracks[a] and transformed(tracks[b], -pitch) == sorted(tracks[a]), b
for i in (1,2):
    p, n = tracks['INP'+str(i)], tracks['INN'+str(i)]
    assert transformed(p,2*(7600000+pitch*(i-1)),-1) == sorted(n)
    assert len(p)==7 and sum(line[0]==-1 for line in p)==1
    assert all(w==150000 for l,*_,w in p if l!=-1)
with (base/'Checks/symmetry.csv').open('w',newline='',encoding='utf-8-sig') as f:
    csv.writer(f).writerows(out)
print('ADS1232: 11 RC pairs, 12.40 mm pitch, mirrored four corners and pads, mirrored inputs.')
print('Verified 27 critical routes against the A5 R3 manifest.')
