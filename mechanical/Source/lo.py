import numpy as np
from scipy.interpolate import CubicSpline
import cadquery as cq
def loft(p,r):
 s=np.r_[0,np.linalg.norm(np.diff(p,axis=0),axis=1).cumsum()]
 spline=CubicSpline(s,p)
 def split(a,b):
  S=np.linspace(a,b,13)
  gap=np.linalg.norm(spline(S)-np.linspace(spline(a),spline(b),13),axis=1)
  if gap.max()<.003 and np.linalg.norm(spline(S,1)-spline(a,1),axis=1).max()<.085:return [a]
  return split(a,(a+b)/2)+split((a+b)/2,b)
 pts=split(0,s[-1])+[s[-1]]
 curves=[]
 for v,t in zip(spline(pts),spline(pts,1)):
  u=np.cross(t,[0,0,1])
  wp=cq.Workplane(cq.Plane(cq.Vector(*v),cq.Vector(*u),cq.Vector(*t)))
  curves.append(wp.circle(r).val())
 return cq.Solid.makeLoft(curves,ruled=True)
