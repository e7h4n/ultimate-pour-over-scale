"""Reconstruct substrate solids from PCB source primitives, including the NPTH and plated slots."""
from eda import *
from shapely.geometry import Point,LineString
from shapely.ops import polygonize,unary_union
import numpy as np,trimesh as tm
def shape(name):
 data=json.load(open(base/name/'layout.json'))
 edges=[]
 for e in data['edges']:
  if len(e)==2:pts=e
  else:
   A,B,C=np.array(e);m=np.linalg.solve(np.array([B-A,C-A]),np.array([B@B-A@A,C@C-A@A])/2)
   a,b,c=[math.atan2(y,x) for x,y in [A-m,B-m,C-m]]
   pts=[m+np.linalg.norm(A-m)*np.array([math.cos(u),math.sin(u)]) for u in np.linspace(a,a+2*((b-a+math.pi)%(math.pi*2)-math.pi),65)]
   pts[0]=A;pts[-1]=C
  edges.append(LineString(np.round(pts,4)))
 p=max(polygonize(edges),key=lambda x:x.area)
 assert len(p.interiors)==2,(name,p.area,len(p.interiors))
 for r,d in data['parts'].items():
  for i,x,y,w,h,dr in d['p']:
   if not dr:continue
   u=x+d['x'];v=y+d['y']
   if type(dr)==list:
    W,H=dr
    c=LineString([(u,v-(H-W)/2),(u,v+(H-W)/2)]).buffer(W/2)
   else:c=Point(u,v).buffer(dr/2)
   p=p.difference(c)
 return p
def solid(name):
 p=shape(name);m=tm.creation.extrude_polygon(p,1.6,engine='earcut')
 m.apply_transform(np.diag([1.,-1.,1.,1.]))
 m.apply_translation([-37.4,-105.3,15.75] if name=='Main' else [-48.2,12.6,9.25])
 assert m.is_volume
 return m
if __name__=='__main__':
 for n in ['Rear','Main']:
  p=shape(n);print(n,len(p.interiors),p.bounds,p.area,solid(n).volume)
