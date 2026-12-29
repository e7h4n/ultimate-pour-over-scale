"""Parametric mechanical companion, millimetres, CAD +Y toward rear. No component internals."""
from eda import *
import cadquery as cq
import numpy as np
from substrate import shape
from packages import physical,package
model=cq.Assembly(name='Float35-A4')
log=[];jig=[]
def body(w,h,z):return cq.Workplane('XY').box(w,h,z,centered=(True,True,False)).val()
for n in ['Main','Rear']:
 dest=base/n/'Bodies';dest.mkdir(exist_ok=True)
 j=json.load(open(base/n/'layout.json'));u0,v0,Z0=(-37.4,-105.3,15.75) if n=='Main' else (-48.2,12.6,9.25)
 def V(p):return cq.Vector(u0+p[0],v0-p[1],Z0)
 e=[]
 for seg in j['edges']:
  fn=cq.Edge.makeLine if len(seg)==2 else cq.Edge.makeThreePointArc
  e.append(fn(*map(V,seg)))
 outer,*holes=sorted(cq.Wire.combine(e),key=lambda x:-x.Length())
 thick=1.6
 assert len(holes)==2
 pcb=cq.Solid.extrudeLinear(outer,holes,cq.Vector(0,0,thick))
 for r,d in j['parts'].items():
  for i,x,y,w,h,dr in d['p']:
   if not dr:continue
   wp=cq.Workplane("XY",origin=(u0+d['x']+x,v0-d['y']-y,Z0-.2))
   cut=(wp.slot2D(dr[1],dr[0],90) if isinstance(dr,list) else wp.circle(dr/2)).extrude(2.)
   pcb=pcb.cut(cut.val())
 area=shape(n).area
 assert pcb.isValid() and abs(pcb.Volume()/thick-area)<.025,(n,area,pcb.Volume())
 cq.exporters.export(pcb,str(models/(n+'-PCB.step')))
 model.add(pcb,name=n+'-PCB',color=cq.Color(.008,.27,.24))
 log.append([n,round(pcb.Volume()/thick,5),round(pcb.Volume(),5),len(holes),1])
 for r,d in j['parts'].items():
  h=d['z'];a=d['x']+u0;b=v0-d['y'];sign=1 if d['side']=='F' else -1
  pin=next((q for q in d['p'] if q[0] in ['1','A1B12']),d['p'][0])
  jig.append([n,r,d['pkg'],d['side'],round(a,5),round(b,5),Z0+(thick if sign>0 else 0),pin[0],round(a+pin[1],5),round(b-pin[2],5)])
  if not physical(r,d):continue
  part=package(n,r,d)
  if n=='Main':part.save(str(dest/(r+'_'+d['pkg']+'.step')))
  loc=cq.Location(cq.Vector(a,b,Z0+(thick if sign>0 else 0)),cq.Vector(1.,0.,0.),180 if sign<0 else 0)
  model.add(part,name=n+'-'+r,loc=loc)
for i in range(2):
 plug=body(6.55,7.60,4.).translate((-40.925,-114.70-12*i,11.95))
 model.add(plug,name='OEM-fit-proxy-'+str(i+1),color=cq.Color(.95,.89,.8))
table(base/'Checks'/'step.csv',[['Board','board area mm2','volume mm3','mount slots','kernel valid']]+log)
table(base/'Assembly'/'pin1.csv',[['Board','Ref','land','Face','X','Y','Z','pin1','X1','Y1']]+jig)
groups=defaultdict(list)
for r in csv.DictReader(open(base/'Assembly'/'centers.csv',encoding='utf-8-sig')):
 groups[r['loom']].append(cq.Vector(*[float(r[k]) for k in ['X','Y','Z']]))
cables=cq.Assembly(name='Harness-datums')
for tag,pts in groups.items():
 # CAD wire datums only. Collision authority is the GLB, not spline smoothing here.
 edges=[cq.Edge.makeLine(a,b) for a,b in zip(pts,pts[1:]) if (a-b).Length>.0001]
 line=cq.Wire.assembleEdges(edges)
 cables.add(line,name=tag,color=cq.Color(.85,.32,.12))
cables.save(str(models/'Harness-datums.step'))
target=models/'PCBA.step'
model.save(str(target))
parts=cq.importers.importStep(str(target)).solids()
print('Imported PCBA components and boards:',parts.size(),log)
assert parts.size()>=700 and all(s.isValid() for s in parts.vals())
