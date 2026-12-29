from common import *
from fixtures import extras
from nfc import layers
def hardware():
 d=loadmeshes();check_screws(d)
 for k in rs+bs:
  m=d[k];v=m.vertices
  x,y=m.bounds.mean(axis=0)[:2].round(3)
  z0,z1,z2=np.unique(v[:,2].round(3))
  screw=cq.Solid.makeCylinder(1.9,z1-z0,(x,y,z0)).fuse(cq.Solid.makeCylinder(.825,z2-z1,(x,y,z1)))
  assert abs(screw.Volume()/m.volume-1)<.001
  screw.exportStep(str(parts/(k+'.step')))
 for k in ['Plug1','Plug2','M_U3','M_J2','M_J4','M_J5','M_J9','R_J2']:
  m=d[k];g=cq.Solid.makeBox(*m.extents.round(4),pnt=m.bounds[0].round(4).tolist())
  assert abs(g.Volume()/m.volume-1)<.001,k
  g.exportStep(str(parts/('REF_'+k+'.step')))
def objects(full=True):
 for f in sorted(parts.glob('*.step')):
  n=f.stem
  if n=='H01-Centerlines':continue
  if n.startswith('REF_') and n[4:] in extras and not full:continue
  q=read(f)
  assert q.isValid() and len(q.Solids())>0,n
  if n=='H01-Sleeves':
   for i,r in enumerate(sorted(q.Solids(),key=lambda x:-x.BoundingBox().xmin)):
    assert abs(r.Volume()/(np.pi*od[i]**2/4*ll(P[i]))-1)<.002
    yield 'H01_'+str(i+1),r,f.name
  else:yield n.replace('-','_'),q,f.name
 for k,q in layers().items():yield k,q,'../NFC/'+k+'.step'
def build(full):
 a=cq.Assembly(name='Float35')
 index=[]
 for k,g,f in objects(full):
  rgb='#94A5AF'
  for prefix,col in [('Float34','#E6E9E2'),('D_6','#40494E'),('Glass','#2A3840'),('RingScrew','#EDAE49'),('BoardScrew','#849FAD'),('REF_R_','#4C565A'),('Sound_mesh','#1E2123'),('Main_PCB','#167966'),('Rear_PCB','#167966'),('Factory','#CC5588'),('H05','#1586D3'),('REF_Plug','#F9EEE2'),('NFC_REF','#CF802E'),('NFC_REF_Ferrite','#3F484C'),('Front_Film','#5A7CCA'),('Rear_Film','#5A7CCA'),('H01_Guide','#55BE96'),('REF_E_','#5E7D8E')]:
   if k.startswith(prefix):rgb=col
  if k.startswith('H01_') and k[-1].isdigit():rgb=['#FFB32C','#22BACE','#895AFF','#ED5740'][int(k[-1])-1]
  a.add(g,name=k,color=cq.Color(*[int(rgb[i:i+2],16)/255 for i in [1,3,5]]))
  b=g.BoundingBox()
  index.append([k,f,len(g.Solids()),round(g.Volume(),6),*[round(t,4) for t in [b.xmin,b.xmax,b.ymin,b.ymax,b.zmin,b.zmax]]])
 check_screws([t[0] for t in index])
 print('export',len(index),sum(r[2] for r in index),flush=True)
 dest='Float35' if full else 'Float35-Core'
 a.export(str(out/(dest+'.step')))
 write(dest+'.csv','name,part_file,solids,mm3,x_min,x_max,y_min,y_max,z_min,z_max',index)
 print(dest,'done',flush=True)
if __name__=='__main__':
 hardware()
 build('--core' not in sys.argv)
