from common import *
from scipy.spatial.transform import Rotation
model=np.load(src/'elastic.npz')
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
def run():
 d=world();base=d['Plate']
 obs={}
 for k in ('Ring','Deck','Plug1','Plug2'):
  obs[k]=CM();obs[k].add_object(k,d[k])
 factory=[np.array([r[2:5] for r in rows('Factory.csv') if r[0]==name],float) for name in ['orange','violet','sleeve']]
 dead=[[.2389941,6.528,-61.029]]+[list(map(float,r[1:])) for r in rows('MassDelta.csv')]
 D=transform(beamflex([[.139137,.479,1.057]],1)[0])
 output=[]
 for mode in [2,1]:
  for m,x,y in [(0,0,-47.55),(1,0,-47.55),(2,0,-47.55),(2,0,-37.55),(2,0,-64),(2,-10,-47.55),(2,10,-47.55)]:
   F=dead+[[m,x,y]];p=beamflex(F,-1)[0]
   T=transform(p+panflex(F,mode));Z=transform(p)
   gap=[obs[k].min_distance_single(d['D01_PostSocket'],transform=np.linalg.inv(T)@D) for k in ['Ring','Deck']]
   plugs=[obs[k].min_distance_single(base,transform=np.linalg.inv(T)) for k in ['Plug1','Plug2']]
   h=[];sag=[]
   for path,r in zip(P,od):
    u=move(T,path);h.append(vd(base,u)[1].min()-r/2)
    u[:,2]-=np.interp(-path[:,1],[0,8.8,31,53.13,69,86,96.7,108,118],[0,0,1,0,1,0,0,.5,0])
    sag.append(vd(base,u)[1].min()-r/2)
   ff=[]
   for v,r in zip(factory,[1,1,1.32]):
    t=np.clip(np.r_[0,np.linalg.norm(np.diff(v,axis=0),axis=1).cumsum()][:,None]/26,0,1)
    w=t*t*(3-2*t) if r==1 else 1
    ff.append(vd(base,move(T,v)*w+move(Z,v)*(1-w))[1].min()-r)
   a=[mode,m,x,y,*np.round([max(0,gap[0]),max(0,gap[1]),min(h),min(sag),*ff,*plugs],5)]
   output.append(a)
   print(','.join(map(str,a)),flush=True)
 write('Loaded.csv','mode,kg,X,Y,ring_socket,deck_socket,H01_plate,H01_sag_plate,orange_plate,violet_plate,sleeve_plate,plug1_plate,plug2_plate',output)
if __name__=='__main__':run()
