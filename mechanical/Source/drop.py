"""Open bottom. Vertical approach of nylon assembly from +Z. Cap in its nominal final pose."""
from common import *
from collision import solid
def go():
 d=world();m=CM()
 for k in ('Ring','Btn'):m.add_object(k,d[k])
 group=['Deck','Bar0','Bar1','Spk_Mesh','Spk_Lid','Spk_Driver','Spk_LidTape','Spk_Seal']
 g=tm.util.concatenate([d[k] for k in group])
 rows1=[]
 for z in np.linspace(18,0,181):
  T=tm.transformations.translation_matrix([0,0,z])
  gap,name=m.min_distance_single(g,transform=T,return_name=True)
  hits=[]
  if gap<.0001:
   for k in group:
    _,names=m.in_collision_single(d[k],transform=T,return_names=True)
    for o in names:
     v=abs((solid(d[k].copy().apply_transform(T))^solid(d[o])).volume())
     if v>.0001:hits.append((k,o,round(v,6)))
  rows1.append([round(z,3),name,round(max(0,gap),5),hits])
 print('deck',sum(bool(r[-1]) for r in rows1),[r for r in rows1 if r[-1]][:2],flush=True)
 write('DeckDrop.csv','dZ,nearest,gap_mm,overlap_mm3',rows1)
 solids={k:solid(d[k]) for k in group+['Ring','Btn']}
 rows2=[]
 for k in rs:
  x,y=d[k].bounds.mean(0)[:2].round(3)
  for r,top,name in [(1.9,12,'head'),(.825,17,'shank'),(1.75,10.7,'driver')]:
   q=tm.creation.cylinder(r,top+8,sections=128).apply_translation([x,y,(top-8)/2])
   h=solid(q);hits=[]
   for o in solids:
    v=abs((h^solids[o]).volume())
    if v>.0001:hits.append((o,round(v,6)))
   rows2.append([k,name,r,top,hits])
 print('screws',[r for r in rows2 if r[-1]],flush=True)
 write('ScrewSweep.csv','screw,part,R_mm,Z_end,overlap_mm3',rows2)
if __name__=='__main__':go()
