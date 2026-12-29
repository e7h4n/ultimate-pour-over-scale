"""Independent gate on the loaded .pretty, drill-to-exposed-metal and reference planes. KiCad 7 SWIG API."""
import pcbnew as pcb, csv,json,math,collections
from pathlib import Path
def save(key,headers,rows):
 with open('Checks/'+key+'.csv','w',encoding='utf-8-sig',newline='') as f:
  writer=csv.writer(f);writer.writerow(headers.split());writer.writerows(rows)
def net(obj):return obj.GetNetname().lstrip('/')
def pos(m):return m.x/1e6,m.y/1e6
def dims(fp,sign):
 X,Y=pos(fp.GetPosition())
 return collections.Counter((pad.GetNumber(),round(pos(pad.GetPosition())[0]-X,5),round(sign*(pos(pad.GetPosition())[1]-Y),5),*pos(pad.GetSize()),*pos(pad.GetDrillSize()),pad.GetShape(),pad.GetAttribute(),int(pad.IsOnLayer(pcb.F_Paste if sign==1 else pcb.B_Paste))) for pad in fp.Pads())
results=[];ann=[];area=collections.defaultdict(lambda:[0.,0.,0.,0.]);holes=[]
for b in ['Main','Rear']:
 board=pcb.LoadBoard(b+'/'+b+'.kicad_pcb')
 parts=json.load(open(b+'/layout.json'))['parts']
 vias=[o for o in board.GetTracks() if isinstance(o,pcb.PCB_VIA)]
 for fp in board.GetFootprints():
  r=fp.GetReference();key=r+'_'+parts[r]['pkg'];sym=pcb.FootprintLoad(str(Path(b,'Float.pretty').absolute()),key)
  assert sym
  A=dims(fp,-1 if fp.IsFlipped() else 1);B=dims(sym,1)
  assert A==B,(b,r,A-B,B-A)
  results.append([b,r,key,parts[r]['side'],sum(A.values()),sum(v for q,v in A.items() if q[-1]),'match'])
  for pad in fp.Pads():
   if not pad.GetNumber() or pad.GetDrillSize().x or parts[r]["pkg"]=="Tie":continue
   x,y=pos(pad.GetPosition());w,h=pos(pad.GetSize())
   for v in vias:
    if net(v)!=net(pad):continue
    u,k=pos(v.GetPosition())
    d=math.hypot(max(0,abs(x-u)-w/2),max(0,abs(y-k)-h/2))
    gap=d-v.GetDrillValue()/2e6-.025
    if gap<.10:
     ann.append([b,r,pad.GetNumber(),net(v),round(u-60,4),round(k-60,4),round(gap,4),'center' if d==0 else 'hole_hit' if gap<=0 else 'near'])
 if b!='Main':continue
 zones={z.GetLayer():z for z in board.Zones() if net(z)=='GND'}
 group='CK_P CK_N D0_P D0_N TF_CLK TF_SCK TF_CMD TF0 TF1 TF2 TF3 RAD_CLK RAD_SCK RAD_CMD RAD0 RAD1 RAD2 RAD3 FCK FCLK FCS FD FQ FWP FHOLD I2S_CK FB_HP XP XN'.split()
 launch={k:[pos(v.GetPosition()) for v in vias if net(v)==k] for k in group}
 for o in board.GetTracks():
  k=net(o)
  if k not in group or isinstance(o,pcb.PCB_VIA):continue
  L=o.GetLayer();l=1 if L in [0,2] else 6
  a=pos(o.GetStart());q=pos(o.GetEnd());n=max(1,math.ceil(math.dist(a,q)/.025));ds=math.dist(a,q)/n;row=area[k,L,l]
  row[0]+=n*ds
  for j in range(n):
   x,y=[u+(w-u)*(j+.5)/n for u,w in zip(a,q)]
   if not zones[l].HitTestFilledArea(l,pcb.VECTOR2I(round(1e6*x),round(1e6*y))):
    d=min((math.dist(v,(x,y)) for v in launch[k]),default=1e6)
    row[1]+=ds
    if d>.45:
     row[2]+=ds;row[3]=max(row[3],d)
     holes.append([k,L,l,round(x-60,4),round(y-60,4),round(ds,5)])
save('library','Board Ref land side all_pads_inc_paste paste_count status',results)
save('mask-risk','Board Ref pad net via_X via_Y gap_drill_to_mask_mm type',ann)
save('plane','net KiCad_layer reference_layer sum_mm void_total_mm outside_launch_mm max_distance_to_own_via_mm_1e6_if_none',[[*k,*[round(u,4) for u in v]] for k,v in sorted(area.items())])
save('plane-gaps','net KiCad_layer reference_layer local_x local_y ds_mm',holes)
print('Library',len(results),'Mask',collections.Counter((a[0],a[-1]) for a in ann))
print('Return path gaps in mm',[(k[0],k[1],round(v[2],2)) for k,v in area.items() if v[2]])
