from common import *
from nfc import layers
from itertools import combinations
import manifold3d as mf
def solid(g):
 q=mf.Manifold(mf.Mesh64(vert_properties=g.vertices.astype(np.float64),tri_verts=g.faces.astype(np.uint64)))
 assert q.status()==mf.Error.NoError
 return q
def inspect(d):
 check_screws(d)
 S={k:solid(g) for k,g in d.items()}
 active=[];hits=[];total=0
 for a,b in combinations(d,2):
  total+=1
  if np.any(np.maximum(d[a].bounds[0],d[b].bounds[0])>=np.minimum(d[a].bounds[1],d[b].bounds[1])):continue
  res=S[a]^S[b];v=res.volume();assert res.status()==mf.Error.NoError
  active.append([a,b,round(v,8)])
  if v>.0001:hits.append([a,b,round(v,7)]);print(hits[-1],flush=True)
 print('checked meshes / pairs / broad / above threshold',len(d),total,len(active),len(hits),flush=True)
 write('Overlap.csv','a,b,mm3',active)
 write('Pairs.csv','meshes,total_pairs,box_candidates,above_0.0001_mm3',[[len(d),total,len(active),len(hits)]])
def gaps(d):
 outrows=[]
 for a in ['Ring','Deck','Plug1','Plug2','Loop1','Loop2','Sleeve1','H05']+nms+rs+bs:
  ca=CM();ca.add_object(a,d[a])
  for k,v in d.items():
   if k==a:continue
   dist=np.linalg.norm(np.maximum(0,np.maximum(d[a].bounds[0],v.bounds[0])-np.minimum(d[a].bounds[1],v.bounds[1])))
   if dist>5 and not (a.startswith('Plug') and k in ['M_J2','M_J4','M_J5','M_U3']):continue
   gap=max(0,ca.min_distance_single(v));outrows.append([a,k,round(gap,5)])
 write('Gaps.csv','from,to,mesh_gap_mm',outrows)
if __name__=='__main__':
 d=world();d.update({k:mesh(q) for k,q in layers().items()})
 inspect(d);gaps(d)
