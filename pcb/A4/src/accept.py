"""Review gate only. Independent count and geometry checks. Does not approve production."""
from eda import *
import re, pathlib
def read(p):return list(csv.DictReader(open(base/p,encoding='utf-8-sig')))
rows=[]
def check(label,y,info):
 if not y:raise ValueError((label,info))
 rows.append((label,'PASS',str(info)))
def data(t):return read('Checks/'+t+'.csv')
for board,qty,layers in [('Main',234,8),('Rear',10,4)]:
 physical=next(t for t in data('physical') if t['Board']==board)
 check(board+' parts',int(physical['refs'])==qty and int(physical['layers'])==layers and physical['check']=='match',physical['refs'])
 for kind in ['drc','erc']:
  txt=(base/'Checks'/(board+'.'+kind)).read_text()
  check(board+' '+kind,'Found 0 DRC violations' in txt if kind=='drc' else 'Errors 0  Warnings 0' in txt,'0 issues')
  assert 'Found 0 DRC violations' in txt and 'Found 0 unconnected pads' in txt and 'Found 0 Footprint errors' in txt if kind=='drc' else 'Found 0 ERC violations' in txt or 'Errors 0' in txt
 pcb=(base/board/(board+'.kicad_pcb')).read_text()
 files=re.findall(r'\(model "\$\{KIPRJMOD\}/(Bodies/[^"]+)"',pcb)
 check(board+' local models',len(files)>0 and all((base/board/f).is_file() for f in files),len(files))
 check(board+' under screws',not data(board+'-under-screw'),'no via within check radius')
a=data('library')
check('footprints',len(a)==244 and all(q['status']=='match'for q in a),len(a))
a=[q for q in a if q['Ref'] in ['R31','R32']+['R'+str(j) for i in (121,131) for j in range(i,i+6)]]
check('default open',len(a)==14 and all(q['paste_count']=='0'for q in a),len(a))
check('R16 footprint',len(data('R16-crosscheck'))==12,12)
check('link cases',len(data('link-masks'))==128,128)
a=read('Sim/pin-tests.csv')
check('pin hypotheses',len(a)==16 and all((q['assumed_OEM']==q['fitted'])==(q['PGA128']=='IN RANGE') for q in a),len(a))
for code in ['U3','J8']:
 a=[abs(float(q['delta_clk_mm'])) for q in data('bus') if q['target']==code]
 check('length '+code,len(a)==6 and max(a)<1.27,max(a))
check('return gaps',not data('plane-gaps'),'outside 0.45 mm own via radius')
check('zero joint penetration',all(q['obstacle'].startswith('BoardScrew') and float(q['overlap_mm3'])==0 for q in data('contacts')),len(data('contacts')))
check('internal mates',all(q['allowed_mate']=='1' for q in data('internal')),len(data('internal')))
a=data('insertion')
check('board motion',len(a)==490 and all(q['cumulative overlaps in phase']=='[]' for q in a),len(a))
a=data('plug-slide')
for k in ['P3','P4']:
 b=[float(q['outward_mm'])for q in a if q['plug']==k and q['intersections']]
 check(k+' straight travel limit',min(b)>5.3 and min(b)<6.5,min(b))
a=data('plug-removal')
check('staged exit',len(a)==988 and all(q['hit']=='0'for q in a),min(float(q['gap_mm']) for q in a))
a=data('loaded')
m=min(float(q[k])for q in a for k in ['H03','H04','sleeve','P3','P4','M_J4','M_J5','M_pcb'])
check('loaded plate estimate',len(a)==42 and m>0,m)
a=read('Assembly/wire_length.csv')
check('wire bends',len(a)==14 and all(float(q['sample R'])>=float(q['design min R'])for q in a),len(a))
check('original cables',[(q['ID'],q['guide mm']) for q in a if q['trial mm']=='KEEP']==[('H03','113.19'),('H04','129.42')],'no jumpers')
check('wire check',all(q['FCL hit']=='0'for q in data('wires')),len(data('wires')))
check('PCBA solids',len(data('step'))==2 and all(q['kernel valid']=='1' for q in data('step')),2)
check('service view',[q['Board'] for q in data('service')]==['Rear','Main'],'rear and main')
table(base/'Checks/summary.csv',[['check','review','result']]+rows)
print('A4 review checks',len(rows))
