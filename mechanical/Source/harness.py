from common import *
from scipy.interpolate import CubicSpline
def loft(p,r,breaks=[]):
 s=np.r_[0,np.linalg.norm(np.diff(p,axis=0),axis=1).cumsum()]
 spline=CubicSpline(s,p)
 def split(a,b):
  S=np.linspace(a,b,13)
  gap=np.linalg.norm(spline(S)-np.linspace(spline(a),spline(b),13),axis=1)
  if gap.max()<.003 and np.linalg.norm(spline(S,1)-spline(a,1),axis=1).max()<.085:return [a]
  return split(a,(a+b)/2)+split((a+b)/2,b)
 result=[]
 indices=[0]+breaks+[-1]
 for j,(a,b) in enumerate(zip(indices,indices[1:])):
  pts=split(s[a],s[b])+[s[b]];curves=[]
  for v,t in zip(spline(pts),spline(pts,1)):
   t=t/np.linalg.norm(t)
   if not curves:u=np.eye(3)[np.argmin(abs(t))]
   u-=t*(u@t);u/=np.linalg.norm(u)
   wp=cq.Workplane(cq.Plane(cq.Vector(*v),cq.Vector(*u),cq.Vector(*t)))
   curves.append(wp.circle(r[j]).val())
  q=cq.Solid.makeLoft(curves,ruled=True)
  assert q.isValid() and abs(q.Volume()/(np.pi*r[j]**2*(s[b]-s[a]))-1)<.002
  result.append(q)
 return result
def create():
 def series(n,k):return np.array([row[2:5] for row in rows(n+'.csv') if row[0]==k],float)
 sleeve=series('Factory','sleeve')
 first=series('Factory','orange')
 ends=cKDTree(first).query(sleeve[[0,-1]])
 assert max(ends[0])<1e-5
 for k,p,r,b in [('Factory1',first,[1.,1.32,1.],list(ends[1])),('Factory2',series('Factory','violet'),[1.],[])]+[(k.replace('.','_'),series('NTC',k),[r],[]) for k,r in zip(['H05','H05.1','H05.2'],[.24,.11,.11])]:
  for j,q in enumerate(loft(p,r,b)):
   name=k+('_'+str(j+1) if b else '')
   print(name,round(q.Volume(),4),flush=True)
   q.exportStep(str(parts/(name+'.step')))
if __name__=='__main__':create()
