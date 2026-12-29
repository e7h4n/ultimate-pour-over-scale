"""Float 35. Units mm in assembly frame. Work in an extracted copy."""
import numpy as np, trimesh as tm, csv,sys,os,json,hashlib,math
from pathlib import Path
from scipy.spatial import cKDTree
from trimesh.collision import CollisionManager as CM
import cadquery as cq
out=Path(__file__).resolve().parents[1]
parts=out/'Parts'
check=out/'Checks'
src=out/'Source'
view=out/'View'
def read(p):return cq.importers.importStep(str(p)).val()
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
assert sha(parts/'D-6-Slots.step')=='e41221cfe485f358adb56cfe2144aa27e10263045ddb901c3a5469474091c7cb'
def write(t,header,rows):
 with (check/t).open('w',encoding='utf-8-sig',newline='') as f:
  m=csv.writer(f);m.writerow(header.split(','));m.writerows(rows)
def rows(n):return list(csv.reader((check/n).open(encoding='utf-8-sig')))[1:]
def ll(p):return np.linalg.norm(np.diff(p,axis=0),axis=1).sum()
def mesh(q):
 v,t=q.tessellate(.004,.068)
 g=tm.Trimesh([p.toTuple() for p in v],t)
 assert g.is_volume and abs(g.volume/q.Volume()-1)<.002,(g.is_volume,g.volume,q.Volume())
 return g
def loadmeshes():
 with np.load(src/'meshes.npz',allow_pickle=False) as db:
  return {k[:-3]:tm.Trimesh(db[k],db[k[:-3]+'__f'],process=False) for k in db if k.endswith('__v')}
def world():
 d=loadmeshes()
 d['Deck']=tm.load(parts/'Float34-Frame-Nylon.stl')
 d['Guide']=tm.load(parts/'H01-Guide.stl')
 d['Guide_PSA']=mesh(read(parts/'Guide_tape_budget.step'))
 d['Ring']=tm.load(parts/'D-6-Slots.stl')
 for n,p,r in zip(nms,P,od):d[n]=wire(p,r/2,24)
 return d
def ease(s):
 t=np.clip(s,0,1);return t**3*(10-15*t+6*t**2)
nms=['H01.'+str(k+1) for k in range(4)]
od=[.68,.62,.85,.85]
P=[np.array([r[1:4] for r in rows('Centers.csv') if r[0]==k],float) for k in nms]
upper=('R_post','R_knob','R_stem','R_key','R_ring','R_cushion','R_shoulder')
rs=['RingScrew'+str(i) for i in (0,1,5,6,7,8)]
bs=['BoardScrew'+str(i) for i in range(4)]
def check_screws(keys):
 assert set(i for i in keys if i.startswith('RingScrew'))==set(rs)
 assert set(i for i in keys if i.startswith('BoardScrew'))==set(bs)
def wire(P,r,N=16):
 P=np.array(P);d=np.gradient(P,axis=0);d/=np.linalg.norm(d,axis=1)[:,None]
 a=np.eye(3)[np.argmin(abs(d[0]))];ring=[]
 u=np.linspace(0,2*np.pi,N,endpoint=False)[:,None]
 for i,(p,v) in enumerate(zip(P,d)):
  a=a-v*(a@v);a/=np.linalg.norm(a)
  ring.extend(p+r*(a*np.cos(u)+np.cross(v,a)*np.sin(u)))
 faces=[]
 for i in range(len(P)-1):
  for j in range(N):
   m=N*i+j;n=N*i+(j+1)%N
   faces.extend([[m,n,n+N],[m,n+N,m+N]])
 last=len(ring)-N
 for j in range(1,N-1):faces.extend([(0,j+1,j),(last,last+j,last+j+1)])
 g=tm.Trimesh(ring,faces,process=False)
 assert g.is_volume
 return g
def radius(p):
 a=np.diff(p,axis=0)
 n=lambda x:np.linalg.norm(x,axis=1)
 rr=n(a[:-1])*n(a[1:])*n(a[:-1]+a[1:])/(2*n(np.cross(a[:-1],a[1:]))+1e-18)
 return (rr.min(),p[rr.argmin()+1])
def vd(v,p):
 from vtkmodules.vtkCommonDataModel import vtkPolyData,vtkCellArray,vtkStaticCellLocator
 from vtkmodules.vtkCommonCore import vtkPoints, reference
 from vtkmodules.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray
 if not hasattr(v,'locator'):
  points=vtkPoints(); points.SetData(numpy_to_vtk(v.vertices,deep=True))
  faces=vtkCellArray(); faces.SetData(3,numpy_to_vtkIdTypeArray(v.faces.flatten(),deep=True))
  pol=vtkPolyData();pol.SetPoints(points);pol.SetPolys(faces)
  v.locator=vtkStaticCellLocator();v.locator.SetDataSet(pol);v.locator.BuildLocator()
 c=[0.]*3;u=reference(0);i=reference(0);e=reference(.0)
 close=np.empty_like(p,dtype=float)
 for j,x in enumerate(p):
  v.locator.FindClosestPoint(x,c,u,i,e);close[j]=c
 return close,np.linalg.norm(p-close,axis=1)
