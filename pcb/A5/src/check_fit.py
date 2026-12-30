"""Usage: python src/check_fit.py <original_A4_Assembly.glb>. Millimetres, enclosure coordinates."""
import os
from pathlib import Path
import trimesh as tm, numpy as np, csv
from substrate import solid
import sys
from trimesh.collision import CollisionManager as CM
scene=tm.load_scene(sys.argv[1])
g={}
for n in scene.graph.nodes_geometry:
 t,name=scene.graph[n];o=scene.geometry[name].copy().apply_transform(t);o.apply_transform(tm.transformations.rotation_matrix(np.pi/2,[1,0,0]));o.apply_scale(1e3);g[n]=o
def box(P,ext):
 return tm.creation.box(ext,tm.transformations.translation_matrix(P))
def test(cm,o):
 d,n,z=cm.min_distance_single(o,return_name=True,return_data=True)
 return (round(d,3),n,cm.in_collision_single(o,return_names=True)[1] if d<.001 else '',z.point(n).round(2).tolist())
def tube(P,r):
 P=np.array(P);D=np.gradient(P,axis=0);D/=np.linalg.norm(D,axis=1)[:,None];a=np.eye(3)[np.argmin(abs(D[0]))];ring=[];K=16
 for c,d,radius in zip(P,D,r):
  a=a-d*(a@d);a/=np.linalg.norm(a);b=np.cross(d,a)
  ring.extend([c+radius*(a*np.cos(t)+b*np.sin(t)) for t in np.arange(K)*np.pi*2/K])
 faces=[]
 for i in range(len(P)-1):
  for j in range(K):
   p=i*K+j;q=i*K+(j+1)%K;faces.extend([(p,q,q+K),(p,q+K,p+K)])
 last=len(ring)-K
 for j in range(1,K-1):faces.extend([(0,j+1,j),(last,last+j,last+j+1)])
 return tm.Trimesh(ring,faces,process=False)
def length(p):return np.linalg.norm(np.diff(p,axis=0),axis=1).sum()
def bend(P):
 A=P[1:-1]-P[:-2];B=P[2:]-P[1:-1]
 return np.min(np.linalg.norm(A,axis=1)*np.linalg.norm(B,axis=1)*np.linalg.norm(A+B,axis=1)/np.maximum(2*np.linalg.norm(np.cross(A,B),axis=1),1e-15))
import json
D=Path(__file__).resolve().parents[1]
skipw=[n for n in g if n.startswith(('H01','H02','H05','H06'))]
G={k:v for k,v in g.items()if k not in skipw}
def geomcomponent(b,d,depth=None):
 x0,y0,z0=(-37.4,-105.3,15.75)if b=='Main'else(-48.2,12.6,9.25)
 u=x0+d['x'];v=y0-d['y'];h=depth or d['z']
 return box((u,v,z0+1.6+.5*h if d['side']=='F' else z0-.5*h),(d['w'],d['h'],h))
added={}
for k in [n for n in G if n.startswith('M_TP')]:G.pop(k)
for b in ['Main','Rear']:
 oldbase=json.load(open(D/'src/base'/(b+'.json')))['parts']
 P=json.load(open(D/b/'layout.json'))['parts']
 for ref,d in P.items():
  if d['z']<.05 or (ref in oldbase and all(oldbase[ref][k]==d[k]for k in 'x y z w h side pkg'.split())):continue

  key=b[0]+'_'+ref
  added[key]=geomcomponent(b,d)
  G[key]=added[key]
for i in [1,2,3]:
 name='PH_tail'+str(i);added[name]=G[name]=box((38.65+2*(i-1),-111.38,18.0),(1.35,1.85,1.30))
for name,position,dim in [('M_batplug',(40.65,-103.34,12.78),(7.0,3.8,4.95)),('M_ntcplug',(-20.5,-106.74,14.47),(3.83,3.45,2.40)),('M_spkplug',(40.56,-122.95,14.34),(2.42,3.3,2.42))]:
 added[name]=G[name]=box(position,dim)
# H01 shells. Only the external end has wide pull ears. Measure axial
# ear depth on a sample (1 mm for the fit model). Inner mating is excluded.
ends={'R_plug':(-34.60,-5.30,12.26,1,2.4),'M_plug':(-27.15,-103.94,14.34,-1,2.42)}
def tab(name,width=9.,height=2.8,depth=1.):
 x,y,z,sign,_=ends[name]
 return box((x,y+sign*depth/2,z),(width,depth,height))
for n,(x,y,z,sign,depth) in ends.items():
 stem=box((x,y+sign*(depth+1)/2,z),(6.8,depth-1,2.42))
 added[n]=G[n]=tm.util.concatenate([stem,tab(n)])
def cm5(*ignore):
 cm=CM()
 for n,o in G.items():
  if n not in ignore:cm.add_object(n,o)
 return cm

def read(fn):
 with (D/'Assembly'/fn).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def save(fn,data):
 with (D/'Checks'/fn).open('w',encoding='utf-8-sig')as f:csv.writer(f).writerows(data)
for b in ['Main','Rear']:
 G[b[0]+'_pcb']=solid(b)
cm=cm5()
pair={'M_J2':'M_plug','R_J2':'R_plug','M_J3':'M_batplug','M_J6':'M_ntcplug','M_J7':'M_spkplug'}
pair.update({v:k for k,v in pair.items()})
fit=[['changed envelope','nearest object','gap mm','closest location mm','excluded objects']]
for n,o in added.items():
 exc=[n,'R_pcb' if n.startswith('R_')else 'M_pcb']
 if n in pair:exc.append(pair[n])
 for i in exc:cm.remove_object(i)
 gap,nearest,hits,xyz=test(cm,o)
 fit.append([n,nearest,gap,xyz,'|'.join(exc)])
 for i in exc:cm.add_object(i,G[i])
save('fit.csv',fit)
paths=read('centers.csv');ci=CM();wires={}
results=[['loom','nearest object','gap mm','closest location mm','nearest preceding wire','wire gap mm']]
for row in read('wires.csv'):
 n=row['loom'];skip=row['start and end contact exclusions'].split('|')
 p=np.array([[float(v[k]) for k in 'XYZ']for v in paths if v['loom']==n])
 assert abs(length(p)-float(row['guide length mm']))<.002
 assert abs(bend(p)-float(row['min radius mm']))<.005
 diam=np.array([float(v['OD']) for v in paths if v['loom']==n])
 assert abs(max(diam)-float(row['max OD']))<.00001
 o=tube(p,diam/2)
 for k in skip:cm.remove_object(k)
 gap,j,hits,xyz=test(cm,o)
 for k in skip:cm.add_object(k,G[k])
 pp,nn=test(ci,o)[:2]if wires else ('','')
 results.append([n,j,gap,xyz,nn,pp])
 ci.add_object(n,o);wires[n]=o
save('wires.csv',results)
for r in fit[1:]+results[1:]:
 assert r[2]>0 and (len(r)<6 or r[5]=='' or r[5]>0),r
print(len(fit)-1,'changed rigid bodies;',len(wires),'routes; no contact under the stated exclusions')
out=tm.Scene()
clr={'H01':[47,163,143,255],'H02':[210,86,71,255],'H05':[227,148,51,255],'H06':[85,121,205,255]}
for n,o in {**G,**wires}.items():
 o=o.copy()
 if n in wires:o.visual.vertex_colors=clr[n[:3]]
 elif n in added:o.visual.vertex_colors=[234,229,214,255] if ('plug' in n or '_J' in n) else [101,106,109,255]
 elif n.endswith('_pcb'):o.visual.vertex_colors=[26,98,78,255]
 o.apply_scale(.001).apply_transform(tm.transformations.rotation_matrix(-np.pi/2,[1,0,0]))
 out.add_geometry(o,node_name=n,geom_name=n)
dest=D.parents[1]/'mechanical/PCB-A5/Assembly.glb'
out.export(str(dest))
assert set(tm.load_scene(str(dest)).graph.nodes_geometry)==set(G)|set(wires)
print(len(out.geometry),'meshes read back')


from h01_sweep import sweep
sweep(cm5,save,test,wires,tube,ends,tab,CM)
