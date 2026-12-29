from common import *
D=world()
import math
from trimesh.transformations import translation_matrix as trans,rotation_matrix as rot
from numpy import linspace
def manager(d):
 m=CM()
 for k,g in d.items():m.add_object(k,g)
 return m
ob={k:D[k] for k in ['Ring','Deck','Bar0','Bar1','Spk_Lid','Spk_LidTape','Spk_Driver','Spk_Mesh','Spk_Seal','Btn']}

def go():
 f=open(out/'Checks/Install.csv','w');w=csv.writer(f);w.writerow(['assembly','phase','dy','dz','angle','gap_mm','nearest','overlaps'])
 for m in [True,False]:
  parts={k:v for k,v in D.items() if k.startswith('M_' if m else 'R_') and not k.startswith(('R_ring','R_stem','R_cushion','R_shoulder','R_post','R_key','R_knob'))}
  name='Main' if m else 'Rear'
  if not m:print('rear',list(parts))
  obs={**ob,'M_pcb':D['M_pcb']} if not m else ob
  rest=manager(obs);board=tm.util.concatenate(list(parts.values()))
  stages=([((1.35,-18,5),(1.35,0,5),181),((1.35,0,5),(0,0,5),28),((0,0,5),(0,0,0),51)] if m else [((-2.4,-18,0),(-2.4,0,0),181),((-2.4,0,0),(0,0,0),49)])
  for a,(s,e,n) in enumerate(stages):
   hits=set();mn=1e3
   for y,z,r in linspace(s,e,n):
    T=trans([0,y,z])@rot(-math.radians(r),[1,0,0],[0,-137.8,15.75])
    dist,k=rest.min_distance_single(board,transform=T,return_name=True)
    if dist<.001:
     for key,v in parts.items():
      _,keys=rest.in_collision_single(v,transform=T,return_names=True)
      for j in keys:
       if (key,j) in hits:continue
       mm=v.copy().apply_transform(T)
       dv=abs(tm.boolean.intersection([mm,obs[j]],check_volume=False).volume)
       if dv>.0001:hits.add((key,j))
    mn=min(mn,dist);w.writerow([name,a+1,*np.round([y,z,r,max(0,dist)],6),k,sorted(hits)])
   print(name,a,mn,hits,flush=True)
   assert not hits
 f.close()
if __name__=='__main__':go()
