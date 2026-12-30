"""A5 package illustrations for the board viewer, in local footprint coordinates.
Mechanical checks use the conservative solid envelopes independently.
Dimensions in mm. No production mold drawings are implied."""
import cadquery as cq
from thermal import SPLITS
from pathlib import Path
import math,os
colors={'ic':'292a30','matte':'1D2024','void':'11161C','tin':'BEC5C9','feet':'969B9E','lead':'C3C5C4','pad':'E8B658','pin':'AAB1B3','cream':'DFC79B','tan':'B38B5D','ferrite':'393D42','case':'50555B','can':'ADBABC','shield':'CCD2D4','rf':'193D3D','legend':'9B9C9D','dark':'41484D','white':'E7E6D9','ceramic':'726C60'}
def col(k):return cq.Color(*[int(colors[k][i:i+2],16)/255 for i in (0,2,4)],1.,True)
def physical(r,d):
 return d['z']>.05 and d['pkg']!='Wire' and r not in ('R31','R32') and 'DNP' not in d['val']
def package(board,r,p):
 a=cq.Assembly(name='F35_'+board+'_'+r)
 w,h,z=p['w'],p['h'],p['z'];kind=p['pkg'];sign=1 if p['side']=='B' else -1
 def add(body,c):a.add(body,color=col(c),name=r+'_'+str(len(a.children)))
 def block(x,y,Z,W,H,D,c,rounding=0):
  b=cq.Workplane('XY').box(W,H,D,centered=(True,True,False))
  if rounding:b=b.edges('|Z').fillet(rounding)
  add(b.val().translate((x,y,Z)),c)
 def disk(x,y,Z,r0,d,c):
  add(cq.Solid.makeCylinder(r0,d,cq.Vector(x,y,Z)),c)
 def printtop(s,x,y,Z,sz,c='legend'):
  b=cq.Workplane('XY').text(s,sz,.009,font='DejaVu Sans',kind='bold',combine=False)
  shape=cq.Compound.makeCompound(b.vals())
  if sign==1:shape=shape.rotate((0,0,0),(0,0,1),180)
  add(shape.translate((x,y,Z)),c)
 def rim(W,H,Z,t,r0,x=0,y=0,clr='ic'):
  outer=cq.Workplane("XY").box(W,H,t[1],centered=(True,True,False)).edges('|Z').fillet(r0)
  inner=cq.Workplane("XY").box(W-2*t[0],H-2*t[0],t[1]+1).edges('|Z').fillet(max(.02,r0-t[0])).translate((0,0,t[1]/2))
  add(outer.cut(inner).val().translate((x,y,Z)),clr)
 if kind in ('SH02','SH06','PH03'):
  # Entry is local -Y in CAD after accounting for the PCB underside.
  vertical=kind=='SH02'
  W,H=(h,w) if vertical else (w,h)
  def shell(x,y,Z,b,t,l,c):
   if vertical:block(y,-x,Z,t,b,l,c)
   else:block(x,y,Z,b,t,l,c)
  th=.30 if kind!='PH03' else .55
  shell(0,0,.125,W,H,th,'white')
  shell(0,0,z-th,W,H,th,'white')
  shell(0,H/2-th,.125+th,W,th*2,z-.125-2*th,'white')
  for e in [-1,1]:shell(e*(W/2-th/2),-th,.125+th,th,H-2*th,z-.125-2*th,'white')
  for i,x,y,pw,ph,dr in p['p']:
   if i.startswith('MP'):
    block(x,sign*y,0,pw*.82,ph*.85,.18,'tin')
    continue
   u=-y if vertical else x
   if dr:
    shell(u,2.45,-2.90,.45,.45,5.9,'tin')
    shell(u,.45,2.7,.48,4.5,.48,'pad')
   else:
    shell(u,2.25,.01,.37,1.12,.20,'tin')
    shell(u,.35,1.38,.23,2.85,.26,'pad')
  shell(0,0,z-.04,1.22,.55,.04,'cream')
 elif kind=='PicoBlade6':
  # White side-entry housing, six contacts, exposed mounting tabs.
  block(0,0,.12,10.2,4.2,.32,'cream')
  block(0,1.82,.44,10.2,.56,2.86,'white')
  block(0,0,3.30,10.2,4.2,.40,'white',.10)
  for side in (-1,1):
   block(side*4.84,-.28,.44,.52,3.64,2.86,'white')
   block(side*5.68,0,.02,1.72,2.65,.16,'tin')
   block(side*5.16,0,.18,.23,2.45,1.8,'feet')
  for i,x,y,pw,ph,dr in p['p']:
   if i.startswith('MP'):continue
   block(x,sign*y-.24,0,.43,1.32,.20,'tin')
   block(x,1.96,.18,.38,.46,1.57,'tin')
   block(x,.15,1.46,.30,3.32,.26,'pad')
  disk(-3.125,1.25,3.69,.27,.016,'dark')
 elif kind=='PicoEZ2':
  block(0,0,.13,4.15,4.46,.25,'white')
  block(0,1.66,.35,4.14,1.06,1.43,'white')
  for e in (-1,1):
   block(e*1.79,-.45,.36,.48,3.55,1.36,'white')
   block(e*.6,.4,.35,.32,1.61,1.00,'pad')
  for i,x,y,pw,ph,dr in p['p']:block(x,y*sign,.01,pw*.78,ph*.92,.15,'tin')
 elif kind=='B3U':
  block(0,0,.14,3,2.5,.74,'matte',.09)
  block(0,0,.89,2.83,2.39,.19,'can',.10)
  disk(0,0,1.08,.83,.13,'dark')
  disk(0,0,1.21,.71,.39,'void')
  for e in [-1,1]:block(1.56*e,0,.01,.86,1.12,.18,'tin')
 elif kind=='MX4':
  # Simplified shroud, open toward -X. Local +Y becomes -Y on the B side.
  block(-.50,0,0,4.2,6.75,.37,'white',.08)
  block(-.50,0,z-.44,4.2,6.75,.44,'white',.08)
  block(1.16,0,.37,.88,6.75,z-.81,'white',.06)
  for side in (1,-1):
   block(-.94,side*3.09,.37,3.32,.57,z-.81,'white',.06)
   block(-.8,side*4.03,.3,2.8,1.31,2.05,'white',.08)
   block(-.5,side*4.43,0,2.73,1.28,.30,'tin',.04)
   block(-.48,side*4.845,.3,1.91,.35,1.53,'tin',.03)
  for i in range(4):
   y=1.875-i*1.25
   block(2.30,y,0,1.4,.43,.19,'lead')
   block(1.72,y,.19,.24,.43,1.75,'lead')
   block(-.45,y,1.60,2.34,.34,.30,'pad')
  disk(-1.95,2.81,z,.22,.01,'dark')
 elif kind in ('0402','0603','0805','1206','SOD323','SOD523','DPY'):
  v=h>w;long=max(w,h);short=min(w,h);gap=.19*long
  def xx(x,Z,W,H,D,c):block(0 if v else x,x if v else 0,Z,H if v else W,W if v else H,D,c,min(.035,W*.15))
  c='ic' if r[0] in 'DR' else 'tan' if r.startswith('C') else 'white' if r[0]=='F' and r[1].isdigit() else 'ferrite'
  xx(0,.035,long-2*gap,short*.985,z-.06,c)
  for i in [-1,1]:xx(i*(long-gap)/2,0,gap,short,z,'tin')
  if r.startswith('D'):
   q=p['p'][0];sgn=math.copysign(1,q[2]*sign if v else q[1])
   xx(sgn*long*.19,z-.025,long*.07,short*.9,.018,'lead')
 elif kind=='BM23':
  block(0,0,0,w-.34,h,.08,'void',.18)
  rim(1.84,6.6,.08,(.16,.22),.24)
  block(0,0,.08,.64,5.86,.185,'dark',.14)
  for i,x,y,pw,ph,dr in p['p']:
   if int(i)<=30:
    block(math.copysign(.685,x),-y,.16,.22,.135,.127,'pad')
    block(math.copysign(1.065,x),-y,0,.26,.16,.115,'pad')
   else:block(x,-y,0,pw*.85,ph*.88,.17,'pad')
 elif kind=='C6MINI':
  block(0,0,0,w,h,.68,'rf',.12)
  block(0,2.35,.68,w-.88,11.26,1.71,'feet',.39)
  block(0,2.35,2.39,w-1.0,11.14,.096,'shield',.41)
  printtop('C6',0,2.5,2.486,2.35,'dark')
  # antenna area deliberately unmarked
 elif kind=='TF01A':
  block(0,.55,0,15.96,13.25,.35,'matte',.26)
  for i,x,y,pw,ph,dr in p['p']:
   if i and int(i)<10:block(x,-5.58,.01,.44,1.96,.19,'pad')
  for i in (-1,1):
   block(i*7.57,.55,.35,.79,13.16,1.69,'feet',.06)
   block(i*6.8,.55,.35,.73,13.16,1.41,'void',.06)
  block(0,-4.22,.35,12.85,3,1.45,'matte',.15)
  lid=cq.Workplane('XY').box(15.28,11.74,.26).edges('|Z').fillet(.26)
  for x in [-5.75,5.75]:
   for y in [-3.98,2.55]:
    cut=cq.Workplane('XY').box(.62,2.22,2).edges('|Z').fillet(.2).translate((x,y,0));lid=lid.cut(cut)
  lid=lid.cut(cq.Workplane('XY').circle(2.6).extrude(2,both=True).translate((0,7.32,0)))
  add(lid.val().translate((0,.76,1.96)),'can')
  printtop('TF',0,1,2.09,1.42,'dark')
 elif kind=='HRO16':
  outer=cq.Workplane("XY").box(w,h,z).edges('|Y').fillet(1.32)
  inner=cq.Workplane("XY").box(w-.48,h,z-.48).edges('|Y').fillet(1.10).translate((0,.96,0))
  add(outer.cut(inner).val().translate((0,1.405,z/2)),'tin')
  block(0,-1.02,.26,8.21,.64,2.66,'ic',.14)
  block(0,1.63,1.26,6.7,5.25,.56,'matte',.20)
  for i in range(12):block(-2.75+i*.50,2.34,1.82,.18,2.6,.02,'pad')
  for i,x,y,pw,ph,dr in p['p']:
   if not dr:block(x,-y,0,pw*.8,1.25,.2,'tin')
   elif i:block(x,-y,-1.92,.31,ph-.65,2.18,'tin',.07)
 elif kind=='XKB5858':
  block(0,0,0,5.8,5.8,5.72,'cream',.26)
  block(0,0,5.72,5.67,5.68,.08,'tin',.24)
  block(0,5.1,1.4,3,4.4,3,'matte',.24)
  for i,x,y,pw,ph,dr in p['p']:block(x,-y,-1.94,.39,.36,2.2,'feet')
  for x in (-2.1,2.1):
   for y in (-2.1,2.1):disk(x,y,5.8,.27,.006,'dark')
 elif kind=='3225':
  block(0,0,0,w,h,.35,'ic',.18);block(0,0,.35,w-.14,h-.14,z-.36,'can',.3)
  printtop('40',0,0,z-.01,.68,'dark')
 elif r.startswith('L'):
  block(0,0,0,w,h,z-.02,'case',.33)
  if r in ('L3','L4'):disk(0,0,z-.02,1.68,.01,'ferrite')
  printtop({'L1':'1R5','L2':'2R2','L5':'1R5','L6':'2R2'}.get(r,'100'),0,0,z-.01,.45 if r=='L6' else .72)
 else:
  leg=kind.startswith(('SOT','MSOP','TSSOP','SO2'))
  W={'SOT23':1.6,'SOT23-5':1.6,'SOT23-6':1.6,'MSOP10':3,'SO208':5.27,'TSSOP24':4.38}.get(kind,w-.085)
  H=h-.06 if leg else h-.085
  bodyZ=.135 if leg else .06
  block(0,0,bodyZ,W,H,z-bodyZ-.012,'ic',min(W,H)*.045)
  for i,x,y,pw,ph,dr in p['p']:
   # Split board lands are not extra leads on the package.
   if board == 'Main' and r in SPLITS and i == SPLITS[r][0]:continue
   if not i or (pw>1.09 and ph>1.09) or (kind=='DSJ14' and i=='15'):continue
   y*=sign
   if leg:
    k=math.copysign(1,x);end=min(abs(x)+pw*.24,w/2+.26);start=W/2-.01;L=end-start
    block(k*(start+.5*L),y,.025,L,ph*.73,.12,'lead')
    block(k*(start+.14),y,.145,.30,ph*.73,z*.31,'feet')
   else:
    block(x,y,0,pw*.88,ph*.86,.10,'lead')
  first=p['p'][0]
  disk(math.copysign(W*.346,first[1]),math.copysign(H*.34,first[2]*sign),z-.012,min(.31,W*.065),.009,'legend')
  if r in ('U1','U2','U13','U14'):
   printtop({'U1':'P4','U2':'128','U13':'1232','U14':'1232'}[r],0,0,z-.012,2.08 if r=='U1' else .96 if r=='U2' else .8)
 return a
if __name__=='__main__':
 import json
 for n in ['Rear','Main']:
  dest=Path(n)/'Bodies';dest.mkdir(exist_ok=True)
  for r,d in json.load(open(n+'/layout.json'))['parts'].items():
   if physical(r,d):package(n,r,d).save(str(dest/(r+'_'+d['pkg']+'.step')))
