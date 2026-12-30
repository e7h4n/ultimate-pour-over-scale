"""Read both saved KiCad boards in integer nanometres. Check row and column
spacing, mounting face, pad axes and probe coordinates against the placement."""
import csv
import json
from pathlib import Path
import pcbnew as pcb

base = Path(__file__).resolve().parents[1]
mm = 1_000_000
rows = [['board','group','ref','face','x mm','y mm','pad axis']]
boards = {}
def pos(obj):
    v = obj.GetPosition()
    return v.x - 60 * mm, v.y - 60 * mm

for board, count in [('Main',257),('Rear',12)]:
    brd = pcb.LoadBoard(str(base/board/(board+'.kicad_pcb')))
    boards[board] = brd
    parts = json.loads((base/board/'layout.json').read_text())['parts']
    fps = {fp.GetReference():fp for fp in brd.GetFootprints()}
    assert brd.GetCopperLayerCount()==4 and len(fps)==count and fps.keys()==parts.keys()
    for key,fp in fps.items():
        item = parts[key]
        assert pos(fp)==tuple(round(item[k]*mm) for k in ('x','y')), (board,key)
        assert fp.GetLayer()=={'B':pcb.B_Cu,'F':pcb.F_Cu}[item['side']], (board,key)

    def xy(ref):
        return pos(fps[ref])

    def group(name, refs, side, axis, same=None, pitch=None):
        keys = refs.split()
        points = [xy(ref) for ref in keys]
        for ref,(x,y) in zip(keys,points):
            assert parts[ref]['side']==side,ref
            pads = list(fps[ref].Pads())
            if ref.startswith('TP'):
                assert len(pads)==1 and pos(pads[0])==(x,y),ref
                a = 'point'
            else:
                assert len(pads)==2,ref
                (x1,y1),(x2,y2)=map(pos,pads)
                assert x1+x2==2*x and y1+y2==2*y and (x1==x2)!=(y1==y2),ref
                a='horizontal' if y1==y2 else 'vertical'
                assert a==axis,ref
            rows.append([board,name,ref,side,x/mm,y/mm,a])
        if same is not None:
            assert len({pt[same] for pt in points})==1, name
        if pitch is not None:
            assert all(v[1-same]-u[1-same]==round(pitch*mm)
                       for u,v in zip(points,points[1:])), name

    def centre(k,refs):
        z = [xy(r)[k] for r in refs.split()]
        assert len(set(z))==1,refs
        return z[0]

    h,v = 'horizontal','vertical'
    if board=='Main':
        group('speaker beads','FB1 FB2','B',h,1,3.55)
        group('speaker bypass','C22 C23','B',h,1,3.55)
        assert centre(0,'FB1 C22') < centre(0,'FB2 C23')
        assert xy('C22')[1]-xy('FB1')[1]==1250000
        group('C6 supply','C83 C82 R60','B',v,0)
        group('C6 horizontal','R61 R71 R62 R72','B',h,1,2)
        group('C6 vertical','R73 R74 R75','B',v,1,1.25)
        assert centre(1,'R72 R73')==12660000
        group('bias centre','C30 R33 R31 R32','B',h,0)
        group('bias lower','C32 C33','B',h,0)
        centre(1,'C30 C33')
        centre(1,'R33 C31 C32')
        for u,w in [('C31','C32'),('TP1','TP4'),('TP2','TP3')]:
            assert xy(u)[0]+xy(w)[0]==2*xy('R33')[0]
        group('P4 supply','C50 C51','B',h,1,5.2)
        assert xy('C50')[0]+xy('C51')[0]==2*xy('U1')[0]
        group('P4 row 1','C65 C64 C63','B',v,1,1.05)
        group('P4 row 2','C62 C60','B',v,1,1.05)
        group('P4 row 3','TP35 C61 C59','B',v,1,1.05)
        group('Flash','R58 C77 C52 C53','B',h,0,.96)
        group('Flash neighbours','R51 R53','B',v,1,.95)
        centre(1,'R51 C53')
        centre(0,'C65 TP35')
        centre(0,'C64 C62 C61')
        centre(0,'C63 C60 C59')
        assert xy('C61')[1]-xy('C62')[1]==xy('C62')[1]-xy('C64')[1]==1850000
        group('NTC','C93 R10 R11 C14','B',v,1,.76)
        group('power probes','TP32 TP34 TP33 TP36 TP37','B',None,1)
        group('battery probes','TP31 TP30','B',None,1,1.75)
        centre(0,'TP36 TP31')
        centre(0,'TP37 TP30')
        assert [xy(k)[0] for k in 'TP32 C3 TP34 TP33 TP36 TP37'.split()]==[37500000+i*1750000 for i in range(6)]
        group('FPC sides','R43 R37','F',h,1,5)
        assert xy('R43')[0]+xy('R37')[0]==2*xy('J1')[0]
        group('touch pull-ups','R145 R146','F',h,0,1.10)
        group('touch control','R144 R147','F',h)
        centre(0,'R144 U18')
        centre(1,'R147 U18')
        centre(0,'R145 C39 R36 R37')
        group('front bypass','C87 C88','F',h,0)
        group('front filter','C149 C13','F',v,1,1.55)
        group('regulator','C142 C141 C143','F',h,0)
        assert xy('C141')[1]+xy('C143')[1]==2*xy('U16')[1]
        group('front memory','R55 C78','F',h,0,1.6)
        with (base/'Firmware/Probe.csv').open(encoding='utf-8-sig') as f:
            probe = list(csv.DictReader(f))
        assert {r['Point'] for r in probe}=={k for k in parts if k.startswith('TP')}
        for r in probe:
            ref = r['Point']
            x,y = xy(ref)
            assert r['side']==parts[ref]['side']
            assert r['Signal']==parts[ref]['ns']['1'],ref
            assert round(float(r['X_mm'])*mm)==x-37400000 and round(float(r['Y_mm'])*mm)==-105300000-y,ref
    else:
        group('Type-C','R2 D4 D5 R1','F',v,1)
        assert xy('R2')[0]+xy('R1')[0]==xy('D4')[0]+xy('D5')[0]==35650000
        group('rear protection','D1 C1','B',h,0,3.25)
with (base/'Checks/alignment.csv').open('w', encoding='utf-8-sig',newline='') as f:
    csv.writer(f).writerows(rows)
print('Checked',len(rows)-1,'aligned locations plus',len(probe),'probe records against the saved PCBs.')
