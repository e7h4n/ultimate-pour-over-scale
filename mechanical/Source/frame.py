from common import *
def framecheck():
 d=read(parts/'D-6-Slots.step')
 assert d.isValid() and len(d.Solids())==1
 mesh(d).export(parts/'D-6-Slots.stl')
 bores=[];caps=[]
 for f in d.Faces():
  if f.geomType()!='CYLINDER':continue
  c=f._geomAdaptor().Cylinder();r=c.Radius();x,y,z=np.round(c.Location().Coord(),5)
  if abs(r-1.3)<.00001:
   assert abs(c.Axis().Direction().Z())>.999
   bores.append((x,y))
  if abs(r-.75)<.00001:
   b=f.BoundingBox()
   assert abs(c.Axis().Direction().Y())>.999
   assert np.allclose([b.ymin,b.ymax,b.zmin,b.zmax],[11.6,14,11.65,13.15],atol=.0001)
   caps.append([x,z])
 assert np.allclose(sorted(caps),[[31.75,12.4],[34.45,12.4],[36.95,12.4],[39.65,12.4]])
 assert len(bores)==6
 deck=read(parts/'Float34-Frame-Nylon.step')
 mesh0=read(parts/'Sound_mesh.step')
 b=mesh0.BoundingBox()
 assert np.allclose([b.xmin,b.xmax,b.ymin,b.ymax,b.zmin,b.zmax],[29.2,42.2,11,11.12,9.4,15.4],atol=.0001)
 print('mesh distance to Al',d.distance(mesh0),'to Nylon',deck.distance(mesh0),flush=True)
 # nominal slot projection, all the way back to mesh plane
 tests=[]
 for x in [33.1,38.3]:
  g=cq.Workplane('XZ',origin=(x,14.05,12.4)).slot2D(4.2,1.5).extrude(2.93).val()
  volumes=[g.intersect(body).Volume() for body in [d,deck]]
  assert max(map(abs,volumes))<.00001
  tests.append([x,12.4,4.2,1.5,.75,2.4,round(g.Volume()/2.93,6),*volumes])
 write('Sound.csv','x,z,length,width,cap_R,wall,area_mm2,blocked_by_al_mm3,blocked_by_nylon_mm3',tests)
 positions=[]
 for k in rs+bs:
  g=read(parts/(k+'.step'));b=g.BoundingBox();x,y=b.center.x,b.center.y
  err=min(math.hypot(x-u,y-v) for u,v in bores)
  if k in rs:assert err<.00001
  v1=d.intersect(g).Volume();v2=deck.intersect(g).Volume()
  print(k,round(x,3),round(y,3),v1,v2,flush=True)
  assert max(abs(v1),abs(v2))<.00001
  positions.append([k,round(x,3),round(y,3),round(err,6) if k in rs else 'n/a',round(v1,8),round(v2,8)])
 write('Mounts.csv','name,x,y,al_axis_offset_mm,al_common_mm3,nylon_common_mm3',positions)
 diff=[]
 for n in ['Float34-Frame-Nylon','Glass','Plate','Rear_PCB','Main_PCB','Strip_1','Strip_2','Speaker','Sound_mesh','H01-Sleeves','H01-Guide']:
  g=read(parts/(n+'.step'));v=d.intersect(g).Volume()
  print('common with D',n,v,flush=True)
  diff.append([n,round(v,8)])
  assert abs(v)<.0001
 write('FrameFits.csv','name,intersection_with_al_mm3',diff)
if __name__=='__main__':framecheck()
