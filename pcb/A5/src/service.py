"""Inspection GLB from KiCad models and original service components. Display coordinates only."""
from eda import *
import numpy as np, trimesh as tm,subprocess as sp,tempfile
scene=tm.Scene()
folder=base/'Assembly'
R=np.array([[-1,0,0],[0,0,-1],[0,-1,0]])
def layer(name,mesh,c):
 mesh.visual=tm.visual.ColorVisuals(mesh,face_colors=np.array([*c[:3],255],dtype=np.uint8))
 scene.add_geometry(mesh,node_name=name,geom_name=name)
def combine(store):
 vert=[];faces=[];start=0
 for x,t in store:
  vert.append(x);faces.append(t+start);start+=len(x)
 return tm.Trimesh(np.concatenate(vert),np.concatenate(faces),process=False)
source=tm.load_scene(models/'Assembly.glb')
for name in source.graph.nodes_geometry:
 if name in ['Plate','Feet'] or name.startswith('PH_tail'):continue
 if name.startswith(('M_','R_')) and name not in ['M_TF_loaded','R_post'] and not name.endswith('plug'):continue
 T,key=source.graph[name];m=source.geometry[key].copy().apply_transform(T)
 m.apply_transform(tm.transformations.rotation_matrix(np.pi/2,[1,0,0]))
 m.apply_transform(np.array([[-1,0,0,0],[0,1,0,.064],[0,0,-1,.011],[0,0,0,1]],float))
 c=m.visual.face_colors[0]
 if name=='P3':c=[234,143,74]
 if name=='P4':c=[167,132,213]
 layer(name,m,c)
log=[]
for b,X,Y,Z in [('Rear',-48.2,12.6,9.25),('Main',-37.4,-105.3,15.75)]:
 with tempfile.TemporaryDirectory() as tmp:
  f=Path(tmp)/'components.glb'
  sp.run([os.getenv('KC','kicad-cli'),'pcb','export','glb','--include-pads','--include-silkscreen','--include-soldermask','--user-origin','60x60mm','-o',str(f),str(base/b/(b+'.kicad_pcb'))],check=True,stdout=sp.DEVNULL)
  sub=tm.load_scene(f)
  store=defaultdict(list)
  for name in sub.graph.nodes_geometry:
   T,key=sub.graph[name];m=sub.geometry[key]
   c=m.visual.material.baseColorFactor
   if c is None:c=(100,105,105,255)
   if '_pad' in key:c=[207,161,70]
   if '_PCB' in key or 'soldermask' in key.lower():c={'Main':[48,89,82],'Rear':[48,89,82]}[b]
   if 'silkscreen' in key.lower():c=[246,242,218]
   v=tm.transform_points(m.vertices,T)@R.T+np.array([-X,64+Y,11-Z])/1000
   store[tuple(c[:3])].append((v,m.faces))
  for j,(c,items)in enumerate(store.items()):
   obj=combine(items);layer(b+'-'+str(j),obj,c)
  log.append([b,len(sub.graph.nodes_geometry),len(store),*np.round(sub.extents*1000,3)])
  print(log[-1],flush=True)
target=models/'Service.glb';scene.export(target)
chk=tm.load_scene(target)
assert len(chk.geometry)==len(scene.geometry) and np.allclose(scene.bounds,chk.bounds,atol=2e-6)
print('opened',len(chk.geometry),chk.extents,flush=True)
table(base/'Checks/service.csv',[['Board','meshes','material_groups','X','Z','Y']]+log)
