import cadquery as cq
from pathlib import Path
import shutil, csv, math
import numpy as np
import trimesh as tm
# Input STEP includes the prior 2.50 mm load-cell and NTC clearance.
root=Path(__file__).resolve().parent
out=root/'out' if (root/'out').is_dir() else root.parent
slots=[('rear',-39.9,-31.3,-9.9,-6.9,11.65),('front',-45.70,-39.6,-98.2,-95.2,11.25)]
windows=[(-39.10,-32.10,-9.90,-6.90),(-49.5,-42.50,-54.33,-51.93),(-49.5,-42.5,-98.20,-95.20)]
radius=.75
def box(x,X,y,Y,z,Z):
 return cq.Solid.makeBox(X-x,Y-y,Z-z,cq.Vector(x,y,z))
def tool(slot):
 n,x,X,y,Y,h=slot
 if n=='rear':
  # Horizontal trough floor in X with a 0.90 mm entry flare in Y.
  g=cq.Workplane("YZ",origin=(x,0,0)).polyline([(y-.1,6),(Y+.1,6),(Y+.1,h+.93),(y-.1,h-.03)]).close().extrude(X-x).val()
  return g.fillet(radius,[e for e in g.Edges() if e.BoundingBox().zmin>11.5 and e.BoundingBox().ylen>2])
 g=box(x,X,y-.1,Y+.1,6,h)
 return cq.Workplane(obj=g).edges('|Y and >Z').fillet(radius).val()
def read(f):return cq.importers.importStep(str(f)).val()
def solid(g):
 assert g.isValid() and len(g.Solids())==1
 return g.Solids()[0]
def write(g,p):
 solid(g).exportStep(str(p))
 a=solid(read(p))
 assert abs(g.Volume()-a.Volume())<.0001
 return a
def create(old):
 g=old
 for x,X,y,Y in windows:
  # The outer corner of the forward window meets a screw boss. Fuse to the existing material.
  g=g.fuse(box(x,X,y,Y,16.25,17.55)).clean()
 g=solid(g)
 for i in slots:g=solid(g.cut(tool(i)).clean())
 return g
if __name__=='__main__':
 # Create a separate comparison part. The authoritative v34 component is never overwritten.
 path=root/'Reference'/'Float33-Frame-Nylon-RibTrial.step'
 g=create(solid(read(path)))
 given=solid(read(out/'Parts/Float34-Frame-Nylon.step'))
 d1,d2=abs(g.cut(given).Volume()),abs(given.cut(g).Volume())
 print('Outside, missing (mm3)',d1,d2)
 assert max(d1,d2)<.0001
 write(g,root/'Reference'/'Rebuilt-Nylon.step')
