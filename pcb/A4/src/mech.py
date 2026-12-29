from substrate import solid
from eda import *
import numpy as np,trimesh as tm,sys
from trimesh.collision import CollisionManager as CM
from trimesh.transformations import rotation_matrix,translation_matrix
from scipy.interpolate import CubicSpline
from scipy.spatial.transform import Rotation
out=base/'Assembly'
def read():
 scene=tm.load_scene(sys.argv[1] if len(sys.argv)>1 else src/'Float33.glb')
 g={}
 for n in scene.graph.nodes_geometry:
  mat,geo=scene.graph[n];m=scene.geometry[geo].copy().apply_transform(mat)
  m.apply_transform(rotation_matrix(np.pi/2,[1,0,0]));m.apply_scale(1000)
  g[n]=m
 g['Deck']=tm.load(mechanical/'Parts/Float34-Frame-Nylon.stl')
 g['Ring']=tm.load(src/'m34/Ring.stl')
 for i in [2,3,4]:g.pop('RingScrew'+str(i))
 g['Wire_saddle']=tm.load(mechanical/'Parts/H01-Guide.stl')
 g['Wire_bond']=box(-42.65,-86,17.45,6.8,4.8,.20)
 # Mechanical release Float35. Override static components with the corresponding full assembly geometry.
 scene35=tm.load_scene(mechanical/'Float35.glb')
 for n in scene35.graph.nodes_geometry:
  if n.startswith(('M_','R_','I_')) or n in ('Deck','Ring'):continue
  if n not in g and not n.startswith('NFC_REF'):continue
  mat,geo=scene35.graph[n]
  m=scene35.geometry[geo].copy().apply_transform(mat).apply_transform(rotation_matrix(np.pi/2,[1,0,0])).apply_scale(1000.)
  if n in g:assert abs(g[n].bounds-m.bounds).max()<.025,(n,g[n].bounds,m.bounds)
  g[n]=m
 return g
def box(x,y,z,w,h,k):
 return tm.creation.box([w,h,k],translation_matrix([x,y,z]))
def coords(name,p):
 return (p['x']-37.4,-105.3-p['y'],17.35 if p['side']=='F' else 15.75) if name=='Main' else (p['x']-48.2,12.6-p['y'],10.85 if p['side']=='F' else 9.25)
def bodies(g):
 dic={}
 for name in ['Main','Rear']:
  M=name[0]+'_';dic[M+'pcb']=solid(name)
  for r,p in json.load(open(base/name/'layout.json'))['parts'].items():
   if p["pkg"]=="Tie":continue
   x,y,z=coords(name,p);h=p['z'];z+=h/2*(1 if p['side']=='F' else -1)
   k=M+r
   if k in ['R_SW1','R_J1']:b=g['I_sw' if k=='R_SW1' else 'I_usb']
   else:b=box(x,y,z,p['w'],p['h'],h)
   dic[k]=b
   if name=='Rear' and r in ['SW1','J1']:
    for i,X,Y,w,h,d in p['p']:
     if d and i:dic['R_pin'+r+i]=box(x+X,y-Y,8.85,min(w,.58),max(.45,h-.65),.8)
 for i in range(2):dic['P'+str(i+3)]=box(-40.925,-114.7-i*12,13.95,6.55,7.6,4.)
 return dic
def manager(dic):
 c=CM()
 for n,m in dic.items():c.add_object(n,m)
 return c
def check(fixed,B):
 m=manager(fixed);log=[];contacts=[]
 for n,b in B.items():
  v,k=m.min_distance_single(b,return_name=True)
  if v<.003:
   _,kk=m.in_collision_single(b,return_names=True)
   for q in kk:
    a=fixed[q]
    try:vol=tm.boolean.intersection([a,b],check_volume=False).volume
    except:vol=-1
    contacts.append((n,q,round(vol,5)))
  log.append((round(v,5),n,k))
 table(base/'Checks'/'clearances.csv',[['gap_mm','part','obstacle']]+sorted(log))
 table(base/'Checks'/'contacts.csv',[['part','obstacle','overlap_mm3']]+contacts)
 print('hits',contacts[:33]);print('near',sorted(log)[:15])
def path(g,B):
 obs={k:g[k] for k in ['Ring','Deck','Bar0','Bar1','Spk_Lid','Spk_LidTape','Spk_Driver','Spk_Mesh','Spk_Seal']}
 log=[]
 for side in ['M','R']:
  P={k:v for k,v in B.items() if k.startswith(side+'_')}
  if side=='M':
   phases=[((1.35,-18,5),(1.35,0,5),181),((1.35,0,5),(0,0,5),28),((0,0,5),(0,0,0),51)]
   key='M_pcb';pt=[0,-137.8,15.75]
  else:
   key='R_pcb';pt=[0,12.6,10.85]
   phases=[((-2.4,-18,0),(-2.4,0,0),181),((-2.4,0,0),(0,0,0),49)]
  rest=manager(obs)
  # combine moving models to accelerate distance queries
  body=tm.util.concatenate(list(P.values()))
  for j,(start,end,num) in enumerate(phases):
   hits=set();mn=1e3
   for shift,height,theta in np.linspace(start,end,num):
    mat=translation_matrix([0,shift,height])@rotation_matrix(-math.radians(theta),[1,0,0],pt)
    gap,part=rest.min_distance_single(body,transform=mat,return_name=True)
    if gap<.001:
     _,names=rest.in_collision_single(body,transform=mat,return_names=True)
     if names:
      for k,m in P.items():
       if (k,part) in hits:continue
       _,coll=rest.in_collision_single(m,transform=mat,return_names=True)
       for c in coll:
        mm=m.copy().apply_transform(mat)
        try:dv=tm.boolean.intersection([mm,obs[c]],check_volume=False).volume
        except:dv=-1
        if abs(dv)>.0001:hits.add((k,c))
    mn=min(mn,gap);log.append((side,j+1,round(shift,5),round(height,5),round(theta,5),round(gap,6),part,str(sorted(hits))))
   print('phase',side,j+1,mn,hits,flush=True)
 table(base/'Checks'/'insertion.csv',[['side','phase','dY','dZ','tilt','gap','nearest','cumulative overlaps in phase']]+log)
def build():
 g=read();B=bodies(g)
 fixed={k:m for k,m in g.items() if not k.startswith(('M_','I_')) and k not in ['N_PadZone','W_ffc','W_power0','W_power1']}
 check(fixed,B);path(g,B)
if __name__=='__main__':build()
