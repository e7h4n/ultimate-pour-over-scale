"""Regenerate guide, cable solids, and center lines in original assembly coordinates. mm."""
from common import *
def write(g,p):g.exportStep(str(p))
from lo import loft
def ll(p):return np.linalg.norm(np.diff(p,axis=0),axis=1).sum()
def add(*args):pass
od=[.68,.62,.85,.85]
def ease(s):
 t=np.clip(s,0,1);return t**3*(10-15*t+6*t**2)
from scipy.interpolate import CubicHermiteSpline as HS
lead=HS([2.25,3.95,9.45,15],[11.42,11.635,10.25,10.25],[.24,0,0,0])
def path(i,N=10):
 a=-32.6-2*i;u=-40.60-1.35*i;f=120+2*i
 rad=4.05+1.35*i
 end=f-rad
 k=np.linspace(2.25,end,round((end-2.25)*N)+1)
 x=a+(u-a)*ease((k-11)/26)
 z=lead(np.minimum(k,15.0))
 z+=1.50*ease((k-75)/8.3)*(1-ease((k-89)/6.15))
 z+=4.80*ease((k-98.65)/16.5)
 arc=np.linspace(0,np.pi/2,int(np.ceil(rad*N*np.pi/2))+1)[1:]
 return np.vstack([np.c_[x,-k,z],np.c_[u+rad*(1-np.cos(arc)),-end-rad*np.sin(arc),15.05+arc*0],[-35.30,-f,15.05]])
P=[path(i) for i in range(4)]
guide=cq.Workplane('XY',origin=(-42.65,-86,12.55)).rect(6.8,4.8).extrude(4.8).edges('|Z').fillet(.45).val()
write(guide,out/'Parts/H01-Guide.step');guide.exportStl(str(out/'Parts/H01-Guide.stl'),tolerance=.006,angularTolerance=.07,relative=False); add('Wire_saddle',guide,'#67C6B2')
wireparts=[];edges=[]
for i,p in enumerate(P):
 edge=cq.Edge.makeSplineApprox([cq.Vector(*v) for v in p],tol=.001,minDeg=3,maxDeg=6)
 edges.append(edge)
 circle=cq.Wire.makeCircle(od[i]/2,edge.startPoint(),edge.tangentAt(0))
 q=loft(p,od[i]*.5)
 est=math.pi*(od[i]*.5)**2*ll(p)
 print('wire',i,q.isValid(),q.Volume(),est,edge.Length(),flush=True)
 assert q.isValid() and abs(q.Volume()/est-1)<.002 and abs(edge.Length()-ll(p))<.01
 add('H01_'+str(i+1),q,['#E08B0C','#2AA4B0','#9059C2','#E84E48'][i])
 wireparts.append(q)
q=cq.Compound.makeCompound(wireparts)
q.exportStep(str(out/'Parts/H01-Sleeves.step'))
cq.Compound.makeCompound(edges).exportStep(str(out/'Parts/H01-Centerlines.step'))
with (check/'Centers.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['lead','X','Y','Z','OD_mm'])
 for name,p,d in zip(nms,P,od):w.writerows([[name,*t.round(6),d] for t in p])
