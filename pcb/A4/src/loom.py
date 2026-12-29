from mech import *
import cablepaths as cp
from scipy.interpolate import make_interp_spline
def bez(points):
 a=np.array(points,float);s=np.r_[0,np.linalg.norm(np.diff(a,axis=0),axis=1).cumsum()]
 return make_interp_spline(s,a,k=min(3,len(s)-1))(np.linspace(0,s[-1],max(32,int(5*s[-1]))))
def bend(P):
 A=P[1:-1]-P[:-2];B=P[2:]-P[1:-1]
 return min(np.linalg.norm(A,axis=1)*np.linalg.norm(B,axis=1)*np.linalg.norm(A+B,axis=1)/np.maximum(2*np.linalg.norm(np.cross(A,B),axis=1),1e-15))
def length(P):return np.linalg.norm(np.diff(P,axis=0),axis=1).sum()
def tube(P,r):
 P=np.array(P);D=np.gradient(P,axis=0);D/=np.linalg.norm(D,axis=1)[:,None];a=np.eye(3)[np.argmin(abs(D[0]))];ring=[];K=14
 for c,d in zip(P,D):
  a=a-d*(a@d);a/=np.linalg.norm(a);b=np.cross(d,a)
  ring.extend([c+r*(a*math.cos(t)+b*math.sin(t)) for t in np.arange(K)*math.tau/K])
 faces=[]
 for i in range(len(P)-1):
  for j in range(K):
   p=i*K+j;q=i*K+(j+1)%K;faces.extend([(p,q,q+K),(p,q+K,p+K)])
 last=len(ring)-K
 for j in range(1,K-1):faces.extend([(0,j+1,j),(last,last+j,last+j+1)])
 return tm.Trimesh(ring,faces,process=False)
def cable(g,B):
 lines={};parts={};metrics=[];paths=[];allow={}
 def wire(n,P,od,r,ends,extra=0,src='spline',model=None):
  lines[n]=P;parts[n]=tube(P,od/2) if model is None else model
  allow[n]=set(ends.split());L=length(P)
  metrics.append([n,src,od,round(L,2),round(bend(P),3),r,round(extra,2),int(math.ceil(L+extra)),ends])
  paths.extend([[n,j,*np.round(p,4)] for j,p in enumerate(P)])
 # H01 flat exit, separate conductors. Index increases with -X on both boards.
 for j in range(4):
  name='H01.'+str(j+1)
  rows=[r for r in csv.DictReader(open(mechanical/'Checks/Centers.csv',encoding='utf-8-sig')) if r['lead']==name]
  P=np.array([[float(r[k]) for k in 'XYZ'] for r in rows])
  wire(name,cp.rear(P,j),float(rows[0]['OD_mm']),3,'R_J2 M_J2',9,'Float34 open channels')
 for j in range(3):
  x=35.4+1.55*j;u=38.05+2.3*j
  P=bez([(x,-93,12.65),(x+.26,-95,12.7),(x+1.78,-98,13.4),(u-.33,-101,13.8),(u,-103,14.12),(u,-107.3,15.12)])
  wire('H02.'+str(3-j),P,[1.1,.58,1.1][j],3,'M_J3 E_terminal',4)
 for i in (0,1):
  n='H0'+str(3+i)
  P=cp.free(i)
  wire(n,P,2.,3.,'P'+str(3+i),0,'OEM / NO CUT')
  metrics[-1][-2]='KEEP'
  if i==0:
   B['Sleeve']=tube(P[-85:-10],1.32);allow[n].add('Sleeve')
 P=np.loadtxt(src/'NTC-path.csv',delimiter=',',skiprows=1)
 P=cp.ntc(P[:583])
 wire('H05',P,.48,1.4,'M_J6 N_Probe N_Bond',10,'A4 NTC stem')
 for j,sign in enumerate([1,-1]):
  ps=bez([(P[-1,0]+sign*.12,*P[-1,1:]),(-20.9+sign*.36,-107.15,13.65),(-20.9+sign*.82,-107.10,14.85),(-20.9+sign*.95,-107.10,15.60)])
  wire('H05.'+str(j+1),ps,.22,.8,'M_J6 H05',0,'fanout')
 for i in range(2):
  P=g['Spk_Wire'+str(i)].vertices.reshape(-1,16,3).mean(1)
  wire('H06.'+str(2-i),cp.speaker(P,i),.55,1.15,'M_J7',24,'A4 speaker plus chamber and trim')
 table(out/'centers.csv',[['loom','index','X','Y','Z']]+paths)
 table(out/'wire_length.csv',[['ID','basis','OD','guide mm','sample R','design min R','extra mm','trial mm','end zones']]+metrics)
 return parts,allow,lines
def card(B):
 # TF-01A contact line near y 14.57, cover extends ~14.5 from contacts, card lock +2.65
 B['M_TF_loaded']=box(-13.6,-105.3-22.67,14.62,11.1,15.1,1.1)
def wirecheck(fixed,B,parts,allow):
 log=[]
 # AABB prefilter, collision robust for original triangle meshes
 D={**fixed,**B,**parts}
 cached={}
 for n,b in parts.items():
  m=b.bounds
  if os.getenv('HONLY') and not n.startswith('H01'):continue
  candidates={}
  for k,q in D.items():
   if n==k or k in allow[n] or n in allow.get(k,set()):continue
   if np.any(m[1]+4<q.bounds[0]) or np.any(q.bounds[1]+4<m[0]):continue
   candidates[k]=q
  if not candidates:continue
  c=CM()
  for k,Q in candidates.items():c.add_object(k,Q)
  gap,target,data=c.min_distance_single(b,return_name=True,return_data=True)
  _,hits=c.in_collision_single(b,return_names=True)
  print(n,round(gap,3),target,hits,np.round(data.point(target),2),flush=True)
  for k in candidates:
   if k==target or k in hits or k in ['Plate','Deck','B01_Beam','C01_PanBracket','E_cell','Bar0','Bar1','Ring']:
    if k not in cached:cached[k]=manager({k:candidates[k]})
    gap2=cached[k].min_distance_single(b)
    log.append([n,k,round(gap2,4),int(k in hits)])
 table(base/'Checks'/'wires.csv',[['ID','near','gap_mm','FCL hit']]+log)
def color(n):
 if n in ['P3','P4','M_J4','M_J5']:return '#F4F1E4'
 if n.endswith('pcb'):return '#096B60'
 if n.startswith('H0'):return {'H01':'#1DA5BB','H02':'#D74D50','H03':'#DB7D21','H04':'#7943AC','H05':'#AF52C2','H06':'#4C68BC'}[n[:3]]
 if n.startswith(('M_','R_J','R_SW','R_C','R_D','R_F','R_R','R_pin')):return '#2A3439' if '_U' in n or '_L' in n else '#B9BFC4' if '_J' in n else '#BC925E'
 if n.startswith('NFC_REF'):return '#C09145'
 if n.startswith('E_'):return '#94A2AF'
 if n in ['Deck','Ring','Plate']:return '#667985'
 return '#A4B0B4'
def export(fname,D):
 scene=tm.Scene()
 for n,m in D.items():
  b=m.copy()
  b.visual=tm.visual.ColorVisuals(b,face_colors=np.array([*bytes.fromhex(color(n)[1:]),255],dtype=np.uint8))
  if fname=='Bottom.glb':
   b.apply_transform(np.array([[-1,0,0,0],[0,1,0,64],[0,0,-1,11],[0,0,0,1]],float))
   b.apply_scale(.001)
  else:b.apply_scale(.001);b.apply_transform(rotation_matrix(-math.pi/2,[1,0,0]))
  scene.add_geometry(b,node_name=n,geom_name=n)
 scene.export((models if fname=='Assembly.glb' else out)/fname)
def allparts():
 g=read();B=bodies(g);card(B)
 fixed={k:m for k,m in g.items() if not k.startswith(('M_','I_','W_','H_lead','Spk_Wire')) and k not in ['N_PadZone','N_Cable']}
 parts,allow,lines=cable(g,B)
 return g,fixed,B,parts,allow,lines
if __name__=='__main__':
 g,fixed,B,parts,allow,lines=allparts()
 wirecheck(fixed,B,parts,allow)
 if os.getenv('FAST'):sys.exit()
 check(fixed,B)
 export('Electronics.glb',{**B,**parts})
 export('Bottom.glb',{**{k:v for k,v in fixed.items() if k not in ['Plate','Feet'] and not k.startswith('R_')},**B,**parts})
 export('Assembly.glb',{**fixed,**B,**parts})
 path(g,B)
