"""Float / OCA • C1.  Dimensions in mm, +Y away from operator.
Run in a writable directory with cadquery 2.6.1, trimesh 5.x, lib3mf and numpy.
The distribution guide and paper template describe only the shipped defaults.
"""
from pathlib import Path
import os, hashlib, json
import cadquery as cq
import trimesh as tm
import numpy as np
import lib3mf as lm

WIDTH,LENGTH=25.,110.
EDGE=142.                     # sacrificial squaring station
XFACE=-56.5                   # squaring fence working face
DY1,DY3=0.,0.                 # e.g. -0.15 to move the stop 0.15 towards zero
STOPS={1:WIDTH+DY1,2:EDGE,3:LENGTH+DY3}
BASE=3.6
LIFT=3.6
TOP=BASE+LIFT
TINT=(57,104,109,255)
STEM='Float-OCA-C1'
OUT=Path(os.environ.get('FLOAT_OUT', 'C1-export'))

def brick(x,y,w,d,z,h,r,bevel=0):
    p=cq.Workplane("XY").workplane(offset=z).center(x+w/2,y+d/2).rect(w,d).extrude(h)
    if r: p=p.edges('|Z').fillet(r)
    if bevel: p=p.faces('>Z').edges().chamfer(bevel)
    return p

def raised(x,y,w,d,r=1.25):
    return brick(x,y,w,d,BASE-.20,LIFT+.20,r,.36)

def pocket(points,x,y,depth=.6):
    return cq.Workplane('XY').workplane(offset=TOP-depth).polyline([(x+a,y+b) for a,b in points]).close().extrude(depth+.15)

# Block digits. Minimum groove width 1.05. The flat stop faces stay untouched.
DIGIT={
1:[(-1.65,.85),(-.20,2.20),(.68,2.20),(.68,-1.10),(1.7,-1.10),(1.7,-2.20),(-1.6,-2.20),(-1.6,-1.10),(-.55,-1.10),(-.55,.52),(-.95,.12)],
2:[(-1.8,2.2),(1.8,2.2),(1.8,-.52),(-.62,-.52),(-.62,-1.15),(1.8,-1.15),(1.8,-2.2),(-1.8,-2.2),(-1.8,.53),(.62,.53),(.62,1.15),(-1.8,1.15)],
3:[(-1.8,2.2),(1.8,2.2),(1.8,-2.2),(-1.8,-2.2),(-1.8,-1.15),(.58,-1.15),(.58,-.52),(-1.3,-.52),(-1.3,.53),(.58,.53),(.58,1.15),(-1.8,1.15)]}
# Arrow tips point towards a registration face.
ARROW=[(-2.3,-.65),(.0,-.65),(.0,-2.2),(2.3,0),(.0,2.2),(.0,.65),(-2.3,.65)]
def make():
    assert 23<=STOPS[1]<=27.5 and 106<=STOPS[3]<=112
    assert EDGE-STOPS[3]>=8+21
    p=brick(-79,-9,158,164,0,BASE,6,.35).faces('<Z').edges().chamfer(.35)
    # Twin datum lands and a central lift gap, no locating radius at the work surface.
    for x in (-69,14):
        p=p.union(raised(x,-7.9,55,7.9,1.5))
        p=p.cut(pocket([(b,a) for a,b in ARROW],x+27.5,-4.0))
    p=p.union(raised(-65,34,8.5,50,1.5))
    for y in (43.,75.):
        p=p.cut(pocket(ARROW,-60.75,y))
    for n,y in STOPS.items():
        for x in (-78.,67.):
            p=p.union(raised(x,y,11,8))
            p=p.cut(pocket(DIGIT[n],x+5.5,y+4))
    s=p.val().Solids()[0]
    assert len(p.solids().vals())==1 and s.isValid()
    return s

def mesh(s):
    v,f=s.tessellate(.025,.12)
    t=tm.Trimesh(np.array([p.toTuple() for p in v]),np.array(f),process=True)
    assert t.is_volume and t.body_count==1 and t.euler_number==2
    print("smallest face",t.area_faces.min(),"mesh delta",t.volume-s.Volume())
    assert t.area_faces.min()>1e-7 and abs(t.volume-s.Volume())<s.Volume()*1e-5
    return t
def write3mf(t,path):
    w=lm.get_wrapper()
    model=w.CreateModel()
    obj=model.AddMeshObject()
    obj.SetName(STEM)
    pos=[lm.Position(tuple(v)) for v in t.vertices]
    idx=[lm.Triangle(tuple(f)) for f in t.faces]
    obj.SetGeometry(pos,idx)
    assert obj.IsManifoldAndOriented() and obj.IsValid()
    mat=model.AddBaseMaterialGroup()
    color=mat.AddMaterial('C1 • single filament',lm.Color(*TINT))
    obj.SetObjectLevelProperty(mat.GetResourceID(),color)
    model.AddBuildItem(obj,w.GetIdentityTransform())
    model.QueryWriter('3mf').WriteToFile(str(path))
def generate():
    for d in ('Print','CAD','QA'): (OUT/d).mkdir(exist_ok=True,parents=True)
    s=make()
    cq.exporters.export(s,str(OUT/'CAD'/(STEM+'.step')))
    t=mesh(s)
    t.export(OUT/'Print'/(STEM+'.stl'))
    t.apply_translation((90,17,0))    # plate XY = 11..169, 8..172
    write3mf(t,OUT/'Print'/(STEM+'.3mf'))
    print('CAD mm3:',round(s.Volume(),4),'Mesh mm3:',round(t.volume,4),'faces:',len(t.faces),'plate:',t.bounds)
if __name__=='__main__': generate()
