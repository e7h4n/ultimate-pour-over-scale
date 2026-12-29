from loom import *
g,fixed,B,parts,allow,lines=allparts()
# Slide outward along the connector axis. Wire, latch and tool movement are not part of the rigid test.
rows=[]
for i in range(2):
 k='P'+str(i+3)
 target=B[k]
 for mounted in [True]:
  test={a:m for a,m in {**fixed,**B}.items() if a not in (k,'M_J'+str(i+4),'Sleeve','Plate','Feet') and (mounted or a!='Deck')}
  cam=manager(test)
  for x in np.linspace(0,7.,141):
   T=translation_matrix([-x,0,0])
   gap,part=cam.min_distance_single(target,transform=T,return_name=True)
   hits=cam.in_collision_single(target,transform=T,return_names=True)[1]
   rows.append([k,mounted,round(float(x),4),round(gap,4),part,' '.join(sorted(hits))])
  print(k,mounted,'first hit',next((r for r in rows[-141:] if r[-1]),'none'),'at 6.50',rows[-11],flush=True)
table(base/'Checks'/'plug-slide.csv',[['plug','with_deck','outward_mm','gap_mm','nearest','intersections']]+rows)
service=[]
for k in ['P3','P4']:
 test={a:m for a,m in {**fixed,**B}.items() if a not in (k,'M_J4' if k=='P3' else 'M_J5','Sleeve','Plate','Feet')}
 cam=manager(test);mn=(999,'')
 for i,(a,b) in enumerate([((0,0),(5.3,0)),((5.3,0),(5.3,2)),((5.3,2),(6.5,2)),((6.5,2),(6.5,18))]):
  for x,z in np.linspace(a,b,int(math.dist(a,b)*20)+1):
   T=translation_matrix([-x,0,-z]);q,part=cam.min_distance_single(B[k],transform=T,return_name=True)
   service.append([k,i+1,round(x,4),round(z,4),round(q,4),part,int(cam.in_collision_single(B[k],transform=T))]);mn=min(mn,(q,part))
 print(k,'service clearance',mn,flush=True)
table(base/'Checks'/'plug-removal.csv',[['plug','phase','outward_mm','toward_open_base_mm','gap_mm','nearest','hit']]+service)
