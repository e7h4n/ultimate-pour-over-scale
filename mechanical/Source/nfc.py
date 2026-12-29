"""Mechanical envelope only. No antenna winding pattern or tuning network implied."""
from common import *
def shell(z,h):
 def rounded(w,l,r,z,h):
  return cq.Workplane("XY",origin=(0,-47.55,z)).rect(w,l).extrude(h).edges('|Z').fillet(r).val()
 return rounded(24,48,1.6,z,h).cut(rounded(16,40,1,z-.1,h+.2))
def layers():
 return {k:shell(z,h) for k,z,h in [('NFC_REF_Ferrite',20.15,.25),('NFC_REF_Bond',20.40,.05),('NFC_REF_FPC',20.45,.10),('NFC_REF_PSA',20.55,.10)]}
def tail():
 # plane YZ. Two tangential bends R0.55 on centre, T0.10. Free stub, no connection.
 s=2**-.5
 return (cq.Workplane('YZ',origin=(-7.9,0,0)).moveTo(-71.55,20.55).lineTo(-109.43,20.55)
  .threePointArc((-109.43-.60*s,19.95+.60*s),(-110.03,19.95)).lineTo(-110.03,19.35)
  .threePointArc((-110.53+.50*s,19.35-.50*s),(-110.53,18.85)).lineTo(-114.5,18.85)
  .lineTo(-114.5,18.75).lineTo(-110.53,18.75)
  .threePointArc((-110.53+.60*s,19.35-.60*s),(-109.93,19.35)).lineTo(-109.93,19.95)
  .threePointArc((-109.43-.50*s,19.95+.50*s),(-109.43,20.45)).lineTo(-71.55,20.45).close().extrude(3.2).val())
def slot():
 return cq.Workplane('XY',origin=(-6.3,-90.70,20.25)).rect(4,38).extrude(.4).val()
def trialmesh(d):
 # the only changed piece in this separate study is Glue0, a die cut film
 keep={k:g for k,g in d.items() if k in ['Ring','Deck','Bar0','Bar1','M_pcb','AMOLED','DisplayBond','DriverArea','FoldedFPC','BoardScrew1','Glue1','Glue0','B01_Beam','C01_PanBracket','M_J9','C02_Pan','C03_Pan'] or k.startswith('NFC_REF_')}
 keep['Glue0_option']=keep.pop('Glue0').difference(mesh(slot()),engine='manifold')
 keep['NFC_trial_tail']=mesh(tail())
 return keep
if __name__=='__main__':
 res=out/'NFC'
 for n,q in layers().items():q.exportStep(str(res/(n+'.step')))
 tail().exportStep(str(res/'Trial_tail.step'))
 slot().exportStep(str(res/'Glue0_cut_tool.step'))
 d=world()
 d.update({k:mesh(q) for k,q in layers().items()})
 opt=trialmesh(d)
 assert opt['Glue0_option'].is_volume
 opt['Glue0_option'].export(res/'Glue0_option.stl')
 layers0=layers()
 ref=shell(20.15,.50)
 a=cq.Assembly(name='NFC_Trial')
 for n,g in {**layers0,'Tail_end_open':tail()}.items():a.add(g,name=n)
 a.export(str(res/'Trial.step'))
 data=[]
 for name,g in [('Stack',mesh(ref)),('Tail',mesh(tail()))]:
  mgr=CM();mgr.add_object('ref',g)
  for k,v in ({**d,'Glue0_option':opt['Glue0_option']}).items():
   if k.startswith('NFC_') or np.any(v.bounds[0]-15>g.bounds[1]) or np.any(v.bounds[1]+15<g.bounds[0]):continue
   dist=mgr.min_distance_single(v)
   vol=abs(g.intersection(v,engine='manifold',check_volume=False).volume) if dist<.0001 else 0.
   data.append([name,k,round(max(dist,0),5),round(vol,6)])
   if k in ['Deck','Glue0','Glue1','Glue0_option','Bar1','Bar0','G_cover','C01_PanBracket','B01_Beam','AMOLED','M_pcb','M_J9'] or vol>.0001:print(data[-1],flush=True)
   assert vol<.0001 or (name=='Tail' and k=='Glue0')
 write('NFC.csv','envelope,neighbor,gap_mm,intersection_mm3',data)
