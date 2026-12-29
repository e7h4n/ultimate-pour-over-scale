import numpy as np,ctypes as ct,sys,trimesh as tm
from PIL import Image
from pathlib import Path
folder=Path(__file__).resolve().parents[1]
s=tm.load_scene(folder.parents[1]/'mechanical/PCB-A4/Service.glb')
v=[];f=[];c=[];a=0
for k in s.graph.nodes_geometry:
 if k.startswith('NFC_REF'):continue
 T,name=s.graph[k];m=s.geometry[name]
 V=tm.transform_points(m.vertices,T)*1000
 v.append(V);f.append(m.faces+a);a+=len(V)
 colors=m.visual.face_colors[:,:3].copy()
 if k=='Ring':colors[:]=[128,143,152]
 if k=='Deck':colors[:]=[69,79,89]
 if k=='E_cell':colors[:]=[158,175,189]
 if k=='Sleeve':colors[:]=[174,100,41]
 if k=='H05':colors[:]=[181,92,152]
 if k.startswith('H06'):colors[:]=[46,120,214]
 if k.startswith('H02'):colors[:]=[215,75,73] if k.endswith('1') else [38,43,54] if k.endswith('3') else [252,206,111]
 if k.startswith('H01'):colors[:]=[58,193,204]
 c.append(colors)
F=np.ascontiguousarray(np.vstack(f),np.int32)
C=np.ascontiguousarray(np.vstack(c),np.uint8)
lib=ct.CDLL(sys.argv[1])
def view(name,left,top,w,h,scale):
 V=np.ascontiguousarray((np.vstack(v)-[left,top,0])*[scale,-scale,scale],np.float32)
 W=int(w*scale);H=int(h*scale)
 Z=np.full([H,W],-1e4,np.float32);I=np.zeros([H,W,4],np.uint8)
 lib.raster(W,H,len(F),*[ct.c_void_p(t.ctypes.data) for t in (V,F,C,Z,I)],ct.c_float(scale))
 Image.fromarray(I).save(folder/'View'/(name+'.png'))
view('Open',-60,101,120,181,13)
view('Direct',-59,-14,118,66,20)
for board,x0,y1,w,h,scale in [('Main',-51,-35,90,41,28),('Rear',22,78,28,20,48)]:
 v=[];f=[];c=[];a=0
 for k in s.graph.nodes_geometry:
  if not k.startswith(board+'-'):continue
  T,name=s.graph[k];m=s.geometry[name]
  V=tm.transform_points(m.vertices,T)*1000
  v.append(V);f.append(m.faces+a);a+=len(V);c.append(m.visual.face_colors[:,:3].copy())
 F=np.ascontiguousarray(np.vstack(f),np.int32)
 C=np.ascontiguousarray(np.vstack(c),np.uint8)
 view(board+'-bottom',x0,y1,w,h,scale)
 v=[q*[-1,1,-1] for q in v]
 view(board+'-top',-x0-w,y1,w,h,scale)
