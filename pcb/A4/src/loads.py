from loom import *
# Adapted from Float35/Source/loads.py, supplied compliance matrices.
from scipy.spatial.transform import Rotation
model=np.load(mechanical/'Source/elastic.npz')
def rigid(p,o):
 x,y,z=(p-o).T;rows=np.zeros((len(p),3,6))
 rows[:,:,:3]=np.eye(3)
 rows[:,2,3]=y;rows[:,1,3]=-z
 rows[:,0,4]=z;rows[:,2,4]=-x
 rows[:,1,5]=x;rows[:,0,5]=-y
 return rows.reshape(-1,6)
pads=np.array([[x,y,9.9] for y in (-99.05,-53.13) for x in [-16.43,16.43]])
def transform(d):
 mat=np.eye(4);mat[:3,:3]=Rotation.from_rotvec(d[3:]).as_matrix();mat[:3,3]=d[:3];return mat
def panflex(F,how=2,tag='f',E=69):
 C=model['K']*(E/69)
 B=rigid(pads,np.zeros(3)).reshape(4,3,6)
 R=np.hstack((B,np.tile(np.eye(6)[3:],(4,1,1)))).reshape(24,6)
 free=np.zeros(24,bool)
 for j in range(4):
  free[6*j+2]=True
  if how>=1:free[6*j+3:6*j+5]=True
  if how==2:free[:]=True
 act=np.arange(6) if how==2 else np.array([2,3,4])
 k=np.linalg.inv(np.linalg.inv(C)[np.ix_(free,free)])
 rr=R[np.ix_(free,act)]
 load=sum(np.array([0.,0.,-1.,-y,x,0.])*9.81*m for m,x,y in F)
 dz=np.zeros(6)
 dz[act]=np.linalg.solve(rr.T@k@rr,load[act])
 return dz
def beamflex(F,sign=-1,b='bb'):
 dataB=model
 f=sum(9.81*m*np.array([1.,sign*(y+51.05)-31.69,x]) for m,x,y in F)
 down,ds,dx=dataB['C']@f
 theta=np.array([-sign*ds,dx,0])
 orig=np.array([0,sign*31.69-51.05,11.2])
 d=np.r_[np.array([0.,0.,-down])-np.cross(theta,orig),theta]
 return d,f
def move(t,p):return p@t[:3,:3].T+t[:3,3]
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

g,fixed,B,parts,allow,lines=allparts()
baseplate=g['Plate']
kit=manager({'Plate':baseplate})
def rows(f):return list(csv.reader(open(mechanical/'Checks'/f,encoding='utf-8-sig')))[1:]
dead=[[.2389941,6.528,-61.029]]+[list(map(float,r[1:])) for r in rows('MassDelta.csv')]
series=['H03','H04','Sleeve']
output=[]
for mode in [2,1]:
 for extra in [0,.004,.008]:
  for kg,x,y in [(0,0,-47.55),(1,0,-47.55),(2,0,-47.55),(2,0,-37.55),(2,0,-64),(2,-10,-47.55),(2,10,-47.55)]:
   F=dead+[[kg,x,y],[extra,-10.,-122.]]
   p=beamflex(F,-1)[0];T=transform(p+panflex(F,mode));Z=transform(p)
   gaps=[];where=[]
   for n,rad in zip(series,[1,1,1.32]):
    P=lines['H03'][-85:-10] if n=='Sleeve' else lines[n]
    t=np.clip(np.r_[0,np.linalg.norm(np.diff(P,axis=0),axis=1).cumsum()][:,None]/26,0,1)
    w=t*t*(3-2*t) if rad==1 else 1
    V=move(T,P)*w+move(Z,P)*(1-w)
    dist=vd(baseplate,V)[1]-rad
    gaps.append(dist.min());where.append(P[dist.argmin()])
   ref=next(float(q[9])for q in rows('Loaded.csv') if [float(j) for j in q[:4]]==[mode,kg,x,y])
   for n in ['P3','P4','M_J4','M_J5','M_pcb']:
    gaps.append(kit.min_distance_single(B[n],transform=T))
   output.append([mode,extra*1000,kg,x,y,*np.round(gaps,5),*np.round(where[1],3),ref])
table(base/'Checks/loaded.csv',[['constraints','added_g','kg','X','Y','H03','H04','sleeve','P3','P4','M_J4','M_J5','M_pcb','min_H04_X','min_H04_Y','min_H04_Z','Float35_H04_orig']]+output)
for mode in [2,1]:
 print('Closest by scenario',mode,min([a for a in output if a[0]==mode],key=lambda a:a[6]))
