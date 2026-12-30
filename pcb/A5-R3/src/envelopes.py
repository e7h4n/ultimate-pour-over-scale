"""Rebuild nominal A5-R3 packaging envelopes from the existing R2 chassis.
Kept in mm until the final glTF conversion. Flexible lead sweeps illustrate
clearance and length only. No claim for connector tolerances or RF response.
"""
import csv,json
from pathlib import Path
import numpy as np
import trimesh as tm
from trimesh.collision import CollisionManager as CM
from scipy.interpolate import BSpline,make_interp_spline
from scipy.optimize import brentq
from scipy.spatial.distance import cdist
D=Path(__file__).resolve().parents[1]
R=D.parents[1]
M=R/'mechanical/PCB-A5-R3'
M.mkdir(exist_ok=True,parents=True)
def load():
 scene=tm.load_scene(R/'mechanical/PCB-A5/Assembly.glb')
 g={}
 for n in scene.graph.nodes_geometry:
  t,name=scene.graph[n];o=scene.geometry[name].copy().apply_transform(t);o.apply_transform(tm.transformations.rotation_matrix(np.pi/2,[1,0,0]));o.apply_scale(1e3);g[n]=o
 return g
def box(P,ext):
 return tm.creation.box(ext,tm.transformations.translation_matrix(P))
g=load()
old=json.load(open(R/'pcb/A5/Main/layout.json'))['parts']
current=json.load(open(D/'Main/layout.json'))['parts']
def scene(ex=()):
 cm=CM()
 for n,o in g.items():
  if not n.startswith(tuple(ex)):cm.add_object(n,o)
 return cm
for n in list(g):
 if n.startswith(('NFC_REF_','M_TP')) or n in ('M_R81','M_J9'):g.pop(n)
def trans(d):return np.array([d['x']-37.4,-105.3-d['y'],(17.35+d['z']/2 if d['side']=='F' else 15.75-d['z']/2)])
def check(cm,obj):
 dis,name=cm.min_distance_single(obj,return_name=True)
 return [name,round(dis,3),','.join(sorted(cm.in_collision_single(obj,return_names=True)[1]))]
added=[]
for r,d in current.items():
 if r in old and all(d[k]==old[r][k]for k in ['side','x','y','z','h','w']):continue
 if d['z']<.05:continue
 n='M_'+r; added.append(n)
 g[n]=box(trans(d),[d['w'],d['h'],d['z']])
base=trans(current['J9'])
g['H07_plug']=box([*base[:1],base[1]+4.4,14.15],[9.25,4.6,3.2])
g['H07_exit']=box([base[0],base[1]+7.8,14.15],[7.6,2.2,1.0])
features=[([.20,-.25,.8],[27.3,20.4,1.82]),([-10.2,-.5,3.45],[5.7,13,4.05]),([10.8,0,3.1],[4.5,4.3,3.4]),([.1,0,2.3],[14.7,16.6,1.78]),([-15.45,-.5,3.4],[5.,9.35,3.7])]
# PN7160 MINI features use bounding boxes from vendor STEP, plus plug estimates.
# Positioning allowance for the antenna and foam is a budget only.
g['NFC_window']=box([-44,-68.85,16.40],[13,27,2.10])
def reader(x,y,z):
 for i,(o,d) in enumerate(features):
  g['Mini_'+str(i)]=box(np.array([x,y,z])+[-o[1],o[0],o[2]],[d[1],d[0],d[2]])
 g['RF_plug']=box([x,y+15.3,z+3.1],[4.3,4.9,3.4])
reader(-42.15,-30.55,7.18)
p=[
  [-4.28, -104.66, 14.15],
  [-10, -104.7, 13.75],
  [-16, -105.2, 12.2],
  [-20, -105.5, 11.25],
  [-24.5, -105.8, 11.14],
  [-31.5, -105.7, 10.9],
  [-36.5, -103.5, 10.5],
  [-40.7, -101, 9.35],
  [-42.65, -98, 8.73],
  [-42.65, -93, 8.73],
  [-39, -92, 10],
  [-35.8, -90, 13],
  [-35.35, -80, 14.45],
  [-31.8, -77, 15.4],
  [-25.7, -75, 15.4],
  [-23.35, -71, 14.8],
  [-23.35, -62, 13.8],
  [-26.35, -58.2, 13.55],
  [-31.85, -58.2, 13.55],
  [-34.3, -62, 13.5],
  [-34.8, -70, 11.5],
  [-37.35, -75.4, 9.5],
  [-41, -76, 8.95],
  [-44, -73, 8.85],
  [-44, -64, 8.85],
  [-41.65, -55, 9.4],
  [-41.65, -51.4, 9.4],
  [-41.65, -48.5, 10.58]
]
rf=[
  [-42.15, -12.8, 10.28],
  [-43, -11.9, 10.85],
  [-45.3, -11.8, 11.9],
  [-48, -12.25, 12.6],
  [-48, -16, 14.05],
  [-45, -19.6, 14.55],
  [-41, -21, 14.65],
  [-39.4, -24, 14.8],
  [-39.4, -36.2, 14.9],
  [-41.8, -39, 14.95],
  [-44.3, -37.65, 14.95],
  [-44.6, -34, 14.95],
  [-44.6, -25.6, 14.85],
  [-46.6, -23.5, 14.85],
  [-49.4, -25.4, 14.75],
  [-49.8, -41, 14.35],
  [-49.5, -45.5, 13.1],
  [-49, -50.9, 10],
  [-49, -55, 10],
  [-49, -59, 13.2],
  [-47, -59, 14.5],
  [-44, -55.35, 15.95]
]
def smooth(points):
 q=np.array(points,float)
 t=np.r_[0,np.linalg.norm(np.diff(q,axis=0),axis=1).cumsum()]
 u=np.linspace(0,t[-1],int(t[-1]*3)+1)
 b=make_interp_spline(t,q,k=3,bc_type=([(1,(q[1]-q[0])/t[1])],[(1,(q[-1]-q[-2])/(t[-1]-t[-2]))]))
 a=b(u)
 length=np.r_[0,np.linalg.norm(np.diff(a,axis=0),axis=1).cumsum()]
 rho=np.linalg.norm(b(u,1),axis=1)**3/(np.linalg.norm(np.cross(b(u,1),b(u,2)),axis=1)+1e-15)
 sep=cdist(a,a);sep[np.abs(np.subtract.outer(length,length))<7]=100
 return a,length,rho.min(),sep.min()
def tube(name,points):
 a,length,rho,sep=smooth(points)
 radii=np.ones(len(a)) if name=='RF' else np.interp(length,[0,4,9,16,25,34],[.82,.85,1.2,1.31,1.33,1.55])
 cir=np.linspace(0,2*np.pi,17)[:-1]
 w=np.array([0.,0.,1.])
 vertices=[];faces=[]
 for i,(cen,vec) in enumerate(zip(a,np.gradient(a,axis=0))):
  vec=vec/np.linalg.norm(vec)
  v=np.cross(vec,w);v/=np.linalg.norm(v)
  w=np.cross(v,vec)
  vertices.extend(cen+radii[i]*(np.outer(np.cos(cir),v)+np.outer(np.sin(cir),w)))
  if i:
   for j in range(len(cir)):
    k=(j+1)%len(cir)
    u=(i-1)*len(cir)+j;b=(i-1)*len(cir)+k
    faces.extend([[u,b,b+16],[u,b+16,u+16]])
 for j in range(1,15):
  end=len(vertices)-16
  faces.extend([[0,j+1,j],[end,end+j,end+j+1]])
 return tm.Trimesh(vertices,faces),a,length[-1],rho,sep,radii
def route(q,shift,at,k=3):
 def round_path(delta):
    t=np.r_[np.zeros(k),np.arange(len(q)-k+1),np.full(k,len(q)-k)]
    b=BSpline(t,np.asarray(q)+shift*delta,k)
    return b(np.linspace(0,len(q)-k,100)).tolist()
 return round_path(brentq(lambda d:smooth(round_path(d))[1][-1]-at,0,1))
s=np.zeros_like(np.array(p,float));s[21:25,0]=[-1.,-2.,-3.5,-3.5];s[21:24,1]=[-1.,-2.,-2.];s[16:20,1]=[.5,1.,1.,.5]
p=route(p,s,150)
s=np.zeros_like(np.array(rf,float));s[8:12,1]=[-2.,-3.,-3.,-2.]
rf=route(rf,s,100)
def save(tab,name,header):
 with (D/name).open('w',encoding='utf-8-sig',newline='') as f:
  csv.writer(f,lineterminator='\n').writerows([header]+tab)
rows=[]; guides=[]; sizes=[]
def record(n,group,cm,obj):
 z=check(cm,obj);print(n,z,flush=True)
 rows.append([n,group,*z]);assert z[1]>0 and not z[2],(n,z)
cm=scene(('Mini_','RF_plug'))
for name in ['Mini_0','Mini_1','Mini_2','Mini_3','Mini_4','RF_plug']:
 record(name,'chassis and loom, excluding reader assembly',cm,g[name])
record('NFC_window','all but window',scene(('NFC_window',)),g['NFC_window'])
cm=scene(('M_','H07_'))
for name in added+['H07_plug','H07_exit']:
 record(name,'chassis, excluding Main and mating bodies',cm,g[name])
for name in added:
 d=current[name[2:]]
 for ref,q in current.items():
  if ref==name[2:] or d['side']!=q['side'] or q['z']<.05: continue
  dx=abs(d['x']-q['x'])-(d['w']+q['w'])/2
  dy=abs(d['y']-q['y'])-(d['h']+q['h'])/2
  assert max(dx,dy)>0,(name,ref,dx,dy)
for name,points,ex in [('H07',p,('H07_exit','Mini_4')),('RF',rf,('RF_plug','NFC_window'))]:
 obj,a,l,b,sep,radii=tube(name,points)
 gname=name+'_lead'
 record(gname,'mating contact excluded',scene(ex),obj)
 assert abs(l-(150 if name=='H07'else 100))<.01 and sep>2*max(radii)
 for i,(xyz,radius) in enumerate(zip(a,radii)):
  guides.append([name,i,*xyz.round(5),round(radius,4)])
 sizes.append([name,round(l,4),round(b,4),round(sep,4),'nominal only'])
 g[gname]=obj
save(rows,'Checks/assembly.csv',['body','scope','nearest','gap mm','clashes'])
save(guides,'Assembly/NFC-guides.csv',['name','index','X','Y','Z','radius mm'])
save(sizes,'Checks/loom.csv',['name','length mm','min bend radius mm','min centre distance past 7mm arc mm','status'])
scene3d=tm.Scene()
for n,o in g.items():
 if n in added: col=[40,77,76] if n!='M_J9' else [244,233,214]
 elif n=='Mini_0':col=[73,36,96]
 elif n.startswith('Mini_'):col=[244,233,214] if n not in ('Mini_3',) else [42,48,45]
 elif n=='H07_lead':col=[213,147,68]
 elif n=='RF_lead':col=[92,183,171]
 elif n.startswith('H07') or n=='RF_plug':col=[241,230,208]
 elif n=='NFC_window':col=[196,115,46]
 else:col=None
 if col is not None:o.visual.face_colors=[*col,255]
 pose=tm.transformations.rotation_matrix(-np.pi/2,[1,0,0])
 m=o.copy().apply_scale(.001).apply_transform(pose)
 scene3d.add_geometry(m,node_name=n,geom_name=n)
dest=M/'Assembly.glb'
scene3d.export(dest)
re=tm.load_scene(dest)
assert len(re.graph.nodes_geometry)==len(g)
print('glTF nodes',len(g),sizes)
