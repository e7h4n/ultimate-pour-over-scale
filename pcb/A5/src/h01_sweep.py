"""A5 H01 fit samples only. Cable length tolerance and axial tab depth are unknown."""
from h01 import route,length,bend
import numpy as np

def sweep(cm5,save,test,wires,tube,ends,tab,CM):
 def rig(*omit):
  env=cm5(*omit)
  for n,o in wires.items():
   if not n.startswith('H01.'):env.add_object(n,o)
  return env
 rows=[['case','loom','free path mm','bend radius mm','nearest object','gap mm','nearest previous core','inter-core gap mm']]
 env=rig('M_plug','R_plug','M_J2','R_J2')
 # Sweep only the effect of the two 5 +/- 0.25 mm shells at a fixed total length.
 for tag,mm in (('reference',None),('short',109.5),('nominal',110.),('long',110.5)):
  bundle=CM()
  for i in range(1,7):
   p=route(i,mm)
   n='H01.'+str(i)
   o=tube(p,np.full(len(p),.415))
   d,j,hits,_=test(env,o)
   g,k=test(bundle,o)[:2] if i>1 else ('','')
   assert not hits and d>0 and (g=='' or g>0),(tag,n,d,j,g,k)
   rows.append([tag,n,round(length(p),3),round(bend(p),3),j,d,k,g])
   bundle.add_object(n,o)
  print(tag,rows[-1][2:4],'min rigid gap',min(r[5] for r in rows[-6:]),flush=True)
 save('H01-lengths.csv',rows)
 rows=[['case','plug','ear width mm','height mm','assumed ear depth mm','nearest object','gap mm','excluded parts']]
 for n in ends:
  omit=[n,n[0]+'_J2']
  env=rig(*omit) # Includes the board, all other cable assemblies and their connectors.
  for tag,w,h,depth in [('nominal',9.,2.8,1.),('screen',9.25,3.05,1.10)]:
   d,j,hits,_=test(env,tab(n,w,h,depth))
   assert d>0 and not hits,(n,tag,j,d)
   rows.append([tag,n,w,h,depth,j,d,'|'.join(omit+['H01.*'])])
   print(rows[-1],flush=True)
 save('H01-ears.csv',rows)
