from common import *
name='Float35-Core' if '--core' in sys.argv else 'Float35'
a=cq.Assembly.load(str(out/(name+'.step')))
got={o.name:o.obj.moved(o.loc) for o in a.children}
expected={r[0]:r for r in rows(name+'.csv')}
assert got.keys()==expected.keys(),got.keys()^expected.keys()
check_screws(got)
result=[]
for k,g in got.items():
 r=expected[k]
 dev=abs(g.Volume()-float(r[3]))
 assert g.isValid() and len(g.Solids())==int(r[2]) and dev<.001,(k,dev)
 b=g.BoundingBox();dx=max(abs(np.array([b.xmin,b.xmax,b.ymin,b.ymax,b.zmin,b.zmax])-np.array(r[4:],float)))
 assert dx<.001,(k,dx)
 result.append([k,len(g.Solids()),True,round(dev,8),round(dx,7)])
print(name,len(got),sum(r[1] for r in result),'verified',flush=True)
write(name+'-Readback.csv','name,solids,valid,volume_deviation_mm3,bounds_deviation_mm',result)
