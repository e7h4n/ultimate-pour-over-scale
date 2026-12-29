from common import *
env=world()
def pull(p,d):
 q=p.copy();q[:,2]-=d*ease((-q[:,1]-13)/28)
 L=ll(p);s=np.r_[0,np.linalg.norm(np.diff(q,axis=0),axis=1).cumsum()]
 # continuous length and free tip
 assert s[-1]+.0001>=L
 if s[-1]-L<.0001:return q
 n=np.searchsorted(s,L)
 # Retain the free end on the actual circular arc, not a cut chord.
 i=int(round((-p[-1,1]-120)/2))
 rad=4.05+1.35*i; f=120+2*i
 cut=s[-1]-L
 if cut<=1.25:return np.vstack([q[:n],q[-1]+[-cut,0,0]])
 u=(L-s[n-1])/(s[n]-s[n-1])
 ang=np.arctan2(-q[n-1:n+1,1]-f+rad,-36.55-q[n-1:n+1,0])
 t=ang[0]*(1-u)+ang[1]*u
 return np.vstack([q[:n],[-36.55-rad*np.cos(t),-f+rad-rad*np.sin(t),q[-1,2]]])
def series():
 # First validate approach with rear board by dense distance sampling. Board itself is checked separately.
 P6=[np.vstack([p[:-1:2],p[-1]]) for p in P]
 def test(phase,dy,dz,drop):
  q=[];nr=[];ds=[]
  for i,p in enumerate(P6):
   t=pull(p,drop)+[0,dy,dz];q.append(t)
   nr.append(radius(t)[0])
   ds.append(od[i]*.5+np.zeros(len(t)))
  minpair=min(cKDTree(q[j]).query(q[i])[0].min()-(od[i]+od[j])*.5 for i in range(4) for j in range(i))
  pts=np.vstack(q);rad=np.concatenate(ds)
  best=99;name=''
  for k,g in solids.items():
   # static solids that had been installed when bringing the rear PCB in
   m=np.all((pts>=g.bounds[0]-1.2)&(pts<=g.bounds[1]+1.2),axis=1)
   if not m.any():continue
   gap=min(vd(g,pts[m])[1]-rad[m])
   if gap<best:best=gap;name=k
  assert best>0 and minpair>.25 and min(nr)>3,(best,name,minpair,min(nr),dy,dz,drop)
  return [phase,round(dy,4),round(dz,4),round(drop,4),round(min(min(nr),5.5**2/(6*1.385)),4),round(minpair,4),round(best,4) if name else '>0.77',name]
 keys=['Deck','Guide','Ring','Bar0','Bar1','Btn','AMOLED','RingScrew0','RingScrew1','RingScrew5','RingScrew6','RingScrew7','RingScrew8','BoardScrew0','BoardScrew1','H06.1','H06.2']
 solids={k:env[k] for k in keys if k in env}
 solids['Main_without_J2']=tm.util.concatenate([g for k,g in env.items() if k.startswith('M_') and k!='M_J2'])
 rows=[]
 for ph,s,e,n in [('lift',(-2.4,-18,14.5),(-2.4,0,14.5),91),('slide',(-2.4,0,14.5),(0,0,14.5),49),('lay',(0,0,14.5),(0,0,0),146)]:
  for item in np.linspace(s,e,n):rows.append(test(ph,*item))
  print(ph,min([r for r in rows if r[0]==ph and type(r[6])!=str],key=lambda r:r[6]),flush=True)
 write('Lay-in.csv','stage,dY,dZ,tail_drop,min_R,pair_gap,fixture_gap,nearest',rows)
if __name__=='__main__':series()
