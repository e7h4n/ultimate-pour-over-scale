"""Sweep the two original load-cell plug envelopes. Assembly is open from below, no bottom plate."""
from common import *
from collision import solid
D=world()
rest={k:g for k,g in D.items() if k not in ('Plate','Feet','A03_Center','A04_Center','Plug1','Plug2','Loop1','Loop2','Sleeve1')}
outrows=[]
for k in ['Plug1','Plug2']:
 g=D[k]
 for case,shift in [('side',[-5.,0,0]),('bottom',[0.,0,-18.])]:
  a=g.bounds[0].round(4)+shift;b=g.bounds[1].round(4)
  p=tm.creation.box(b-a).apply_translation(.5*(a+b))
  hard=solid(p)
  cand={n:v for n,v in rest.items() if np.all(v.bounds[1]+5>=a) and np.all(v.bounds[0]-5<=b)}
  cm=CM()
  hits=[]
  for n,v in cand.items():
   cm.add_object(n,v)
   if np.any(v.bounds[1]<a) or np.any(v.bounds[0]>b):continue
   vol=abs((hard^solid(v)).volume())
   if vol>.0001:hits.append((n,vol))
  gap,nearest=cm.min_distance_single(p,return_name=True)
  assert not hits or (k=='Plug2' and case=='side' and len(hits)==1 and hits[0][0]=='RingScrew0'),hits
  exact=0.;limit=''
  if hits:
   exact=cq.Solid.makeBox(*(b-a),pnt=a.tolist()).intersect(read(parts/'RingScrew0.step')).Volume()
   limit=round(50.2-43.8-math.sqrt(1.9**2-.40**2),5)
   assert abs(exact-hits[0][1])<.001
  outrows.append([k,case,*shift,nearest,round(max(0,gap),5),round(exact,6),limit])
  print(outrows[-1],flush=True)
write('PlugSweep.csv','part,approach,dx,dy,dz,nearest,clearance_mm,common_with_screw_mm3,side_travel_first_contact_mm',outrows)
