"""Use the KiCad exported XML netlist as the source for every possible solder selection."""
from eda import *
from xml.etree import ElementTree as ET
from networkx import Graph,connected_components
import itertools
def sheet(n):return list(csv.DictReader(open(base/n,encoding='utf-8-sig')))
x=ET.parse(base/'Checks/Main.xml')
pads={(node.get('ref'),node.get('pin')):n.get('name').lstrip('/') for n in x.findall('.//nets/net')for node in n.findall('node')}
p=json.load(open(base/'Main/layout.json'))['parts']
grid=[];cross=[];variants=[];meas=[]
for i in (1,2):
 j=f'J{i+3}';R=[f'R{110+10*i+a}'for a in range(1,7)]
 # Pin geometry after flipping F -> B and orienting the opening toward -X.
 for v in sheet('src/m34/R16-pads.csv'):
  if v['ref']!='J'+str(i+2):continue
  num=v['pin'] if v['pin']!='MP' else ('5' if float(v['dx'])<0 else '6')
  t=next(q for q in p[j]['p'] if q[0]==num)
  assert t[1:5]==[-float(v['dy']),-float(v['dx']),float(v['h']),float(v['w'])]
  line=next(l for l in (base/'Main/Float.pretty'/(j+'_MX4.kicad_mod')).read_text().splitlines() if l.startswith('(pad "'+num+'"'))
  assert 'roundrect_rratio '+v['rr'] in line and 'F.Paste' in line
  cross.append([v['ref'],v['pin'],j,num,*t[1:5],v['rr'],'match'])
 for r in R:
  assert 'DNP' in p[r]['val']
  assert 'F.Paste' not in (base/'Main/Float.pretty'/(r+'_0603.kicad_mod')).read_text()
 raw=[pads[j,str(t)] for t in range(1,5)]
 out=['AV3','P'+str(i),'N'+str(i),'GND']
 assert raw==[f'X{i}_{k}' for k in range(1,5)]
 valid=[]
 for mask in range(64):
  fit=[r for a,r in enumerate(R) if mask & (1<<a)]
  q=Graph();q.add_nodes_from(raw+out)
  q.add_edges_from((pads[r,'1'],pads[r,'2'])for r in fit)
  comps=list(connected_components(q))
  matrix=[[out.index(y)+1 for y in out if y in next(c for c in comps if x in c)]for x in raw]
  bad=any(len(c.intersection(raw))>1 or len(c.intersection(out))>1 for c in comps)
  complete=not bad and all(len(A)==1 for A in matrix)
  label='REJECT BRIDGE' if bad else 'REJECT OPEN' if mask else 'DEFAULT OPEN'
  if complete:
   seq=''.join(str(t[0])for t in matrix);label={'1423':'A','1243':'B'}[seq];valid.append(label)
   for pin,a in enumerate(matrix,1):
    k=a[0];strip=next(r for r in fit if pads[r,'1']==raw[pin-1])
    assert pads[strip,'2']==out[k-1]
    variants.append([i,label,j+'.'+str(pin),strip,['E+','S+','S-','E-'][k-1],out[k-1],'verify first'])
  grid.append([i,format(mask,'06b'),' '.join(fit) or 'none',*['+'.join(map(str,m)) or '-' for m in matrix],label])
 assert sorted(valid)==['A','B']
 for a,b in itertools.combinations(range(1,5),2):
  meas.append([i,j,a,b,'断电，插头与板分离，低测试电流，扣表笔电阻','','',''])

table(base/'Checks/link-masks.csv',[['channel','mask_6_to_1','fitted','raw1','raw2','raw3','raw4','result']]+grid)
table(base/'Checks/R16-crosscheck.csv',[['old','pad','Main','pad','B_dx','B_dy','w','h','rr','geometry']]+cross)
table(base/'Assembly/Options.csv',[['channel','hypothesis','Main socket','fit after test','function','net','decision']]+variants)
table(base/'Assembly/unpowered.csv',[['ch','socket','a','b','method','Ohm','wire id','note']]+meas)
for i in (1,2):
 for j,net in enumerate(['GND','AV3']):
  q='NT'+str(i*2-1+j)
  assert pads[q,'1']==net and pads[q,'2']==pads[f'U{12+i}',str(15+j)]==['REFN','REFP'][j]+str(i)
for r in ['R31','R32']:
 assert 'F.Paste' not in (base/'Main/Float.pretty'/(r+'_0603.kicad_mod')).read_text()
print(len(grid),'link cases, R16 pads',len(cross))
