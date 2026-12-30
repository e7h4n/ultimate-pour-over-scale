"""A5 H01 only. Rebuild centre lines in Assembly and update Harness.csv by key.
Units mm. Measure between wire exit faces. 120 mm end-to-end less 2 x 5 mm
connector lengths is a fit hypothesis, not a supplier tolerance.
"""
import csv
from pathlib import Path
D=Path(__file__).resolve().parents[1]
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.optimize import brentq
def length(p):
 return np.linalg.norm(np.diff(p,axis=0),axis=1).sum()
def bend(P):
 A=P[1:-1]-P[:-2];B=P[2:]-P[1:-1]
 return np.min(np.linalg.norm(A,axis=1)*np.linalg.norm(B,axis=1)*np.linalg.norm(A+B,axis=1)/np.maximum(2*np.linalg.norm(np.cross(A,B),axis=1),1e-15))
def make(a=0, t1=32, t2=52, hi=12.62,lo=6.97,drop=88.2):
 # Use a single shallow lateral transition and match nominal free length in depth.
 v=np.linspace(5.3,drop,681)
 t=np.clip((v-10)/66,0,1)
 x=-34.60+7.45*t*t*(3-2*t)
 # Reference path (a=0). Keep the rear launch and main rib drop fixed.
 z0=PchipInterpolator([5.3,7.2,10.0,16,32,60,69,77,82,drop],[12.26,11.60,10.79,10.70,10.70,10.5,10.55,11.75,hi,hi])(v)
 # Variable drape between fixed endpoints in the empty chassis bay.
 z1=PchipInterpolator([5.3,7.2,9.95,14,t1,t2,82,drop],[12.26,11.60,10.79,10.42,16.38,7.1,hi,hi])(v)
 z=z0+(z1-z0)*a
 p=np.c_[x,-v,z].tolist()
 x0=-27.15
 # Low passage below the cross-rib and recovery into the main plug.
 r=3.24;angle=np.arccos(1-(hi-lo)/(2*r));end=drop+2*r*np.sin(angle)
 for t in np.linspace(0,angle,50)[1:]:
  p.append([x0,-drop-r*np.sin(t),hi-r*(1-np.cos(t))])
 for t in np.linspace(angle,0,50)[1:]:
  p.append([x0,-end+r*np.sin(t),lo+r*(1-np.cos(t))])
 r=3.08;org=97.58
 for t in np.linspace(0,np.pi/2,50):
  p.append([x0,-org-r*np.sin(t),lo+r*(1-np.cos(t))])
 for t in np.linspace(np.pi/2,0,50):
  p.append([x0,-org-2*r+r*np.sin(t),14.34-r*(1-np.cos(t))])
 p.append([x0,-103.94,14.34])
 p=np.array(p);v=-p[:,1];p[:,0]-=1.15*np.sin(np.pi*np.clip((v-76)/27.94,0,1))**2
 return p

def route(wire,free_mm=110.0):
 assert 1<=wire<=6
 a=0 if free_mm is None else brentq(lambda k:length(make(k))-free_mm,0.,1.)
 p=make(a)
 p[:,0]+=wire-3.5
 assert np.isclose(p[0,0],-34.6+wire-3.5)
 assert np.isclose(p[-1,0],-27.15+wire-3.5)
 # No lateral return loops in the open span. Local offset at the rib is 1.15 mm.
 assert np.min(np.diff(p[p[:,1]>=-76,0]))>=-1e-8
 assert bend(p)>3.
 return p

def rows(file):
 with file.open(encoding='utf-8-sig',newline='')as f:return list(csv.reader(f))
def write(file,r):
 with file.open('w',encoding='utf-8-sig',newline='')as f:csv.writer(f).writerows(r)

def update():
 root=D/'Assembly'
 cf=root/'centers.csv';wf=root/'wires.csv';hf=D.parents[1]/'bom/A5/Harness.csv'
 old=rows(cf);ws=rows(wf);hs=rows(hf)
 pins={}
 for b in ('Main','Rear'):
  pins[b]={int(v[1]):v[3]for v in rows(D/b/'Pins.csv') if v[0]=='J2'and v[1].isdigit()}
 assert pins['Rear']==pins['Main']==dict(enumerate('GND VBUS GND USB_DP USB_DM KEY_N'.split(),1))
 new=[old[0]]
 for i in range(1,7):
  n='H01.'+str(i)
  p=route(i)
  prev=[v for v in old if v[0]==n]
  assert np.allclose(p[[0,-1]],np.array([prev[0][2:5],prev[-1][2:5]],float),atol=1e-6,rtol=0)
  for j,q in enumerate(p):new.append([n,j,*q.round(8),0.83])
  w,=[v for v in ws if v[0]==n]
  w[3:]=[round(length(p),3),round(bend(p),3)]
  h,=[v for v in hs if v[0]==n]
  assert h[1:4]==['J2.'+str(i),pins['Main'][i],'Rear.J2.'+str(i)]
  h[4:]=['Yoeruyo SH 1.0 mm 120MM / 6p / Reverse Double Head，候选 54919221182763',w[3],'名义全长 120 mm 含两端各 5 mm 插头，需实测出线口之间的自由线长、线径和额定电流。两端卡扣相背，断电逐芯测 1→1 至 6→6。跨筋时单层铺平，不留横向回弯。']
  print(n,pins['Main'][i],round(length(route(i,None)),3),'->',w[3], 'min R',w[4])
 new.extend(v for v in old[1:] if not v[0].startswith('H01.'))
 write(cf,new);write(wf,ws);write(hf,hs)
if __name__=='__main__':update()
