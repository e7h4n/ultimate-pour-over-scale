"""Check actual saved KiCad copper and netlist, not only generator memory. Run with pcbnew Python."""
import pcbnew as p,csv,json,xml.etree.ElementTree as ET,math,collections
from pathlib import Path
def read(path):return list(csv.DictReader(open(path,encoding='utf-8-sig')))
def net(x):
 v=x.GetNetname().lstrip('/')
 return '-' if not v or v.startswith('unconnected-') else v
def xy(pos):return round(pos.x/1e6-60,5),round(pos.y/1e6-60,5)
def write(path,rows):
 with open('Checks/'+path+'.csv','w',encoding='utf-8-sig') as f:csv.writer(f).writerows(rows)
summ=[];returns=[];connect={}
for d in ['Main','Rear']:
 b=p.LoadBoard(d+'/'+d+'.kicad_pcb')
 rules=json.loads(Path(d,d+'.kicad_pro').read_text())['board']['design_settings']['rules']
 assert rules['min_through_hole_diameter']==.30
 assert rules['min_via_annular_width']==(.065 if d=='Main' else .10)
 assert rules['min_via_diameter']==(.43 if d=='Main' else .50)
 assert '(copper_finish "OSP")' in Path(d,d+'.kicad_pcb').read_text()
 pads=collections.Counter()
 for fp in b.GetFootprints():
  for pad in fp.Pads():
   if not pad.GetNumber() and pad.GetDrillSize().x==0:continue
   pads[(fp.GetReference(),pad.GetNumber(),net(pad),*xy(pad.GetPosition()))]+=1
 nodes={(node.attrib['ref'],node.attrib['pin']):('-' if a.attrib['name'].startswith('unconnected-') else a.attrib['name'].lstrip('/')) for a in ET.parse('Checks/'+d+'.xml').findall('.//nets/net') for node in a.findall('node')}
 P=read(d+'/Pins.csv');want=collections.Counter((a['Ref'],a['Pad'],a['Net'],round(float(a['local X']),5),round(float(a['local Y']),5)) for a in P)
 assert pads==want,(pads-want,want-pads)
 assert nodes=={(r,i):n for r,i,n,x,y in pads if i}
 c=read(d+'/Copper.csv');via=[o for o in b.GetTracks() if isinstance(o,p.PCB_VIA)]
 # Independent physical contract, in KiCad's integer nanometres.
 sizes=collections.Counter((v.GetWidth(0),v.GetDrillValue()) for v in via)
 expected = ({(450000,300000):650, (440000,300000):4, (430000,300000):3}
             if d=='Main' else {(500000,300000):17})
 assert sizes == expected and all(v.GetViaType()==p.VIATYPE_THROUGH for v in via), (d,sizes)
 tracks=collections.Counter()
 for obj in b.GetTracks():
  l=-1 if isinstance(obj,p.PCB_VIA) else {0:0,2:1,6:2,4:3}[obj.GetLayer()]
  tracks[(net(obj),l,*xy(obj.GetStart()),*xy(obj.GetEnd()),round((obj.GetWidth(0) if l<0 else obj.GetWidth())/1e6,5))]+=1
 want=collections.Counter((a['Net'],int(a['LayerIndex']),*[round(float(a[k]),5) for k in ['X','Y','X2','Y2','Width']]) for a in c)
 assert tracks==want,(list((tracks-want).keys())[:3],list((want-tracks).keys())[:3])
 vip=[];screw=[]
 for v in via:
  a=xy(v.GetPosition())
  for fp in b.GetFootprints():
   for pad in fp.Pads():
    if pad.GetNumber() and pad.GetDrillSize().x==0 and pad.HitTest(v.GetPosition()):
     vip.append([net(v),*a,fp.GetReference(),pad.GetNumber()])
  for x,y in ([(25.9,2.5),(84.3,2.5)] if d=='Main' else [(11,8.7),(22.5,14)]):
   if math.dist(a,(x,y))<2.15:screw.append([net(v),*a,x,y,round(math.dist(a,(x,y)),3)])
 summ.append([d,len(list(b.GetFootprints())),len(nodes),sum(pads.values()),len(set(nodes.values())-{'-'}),len(c)-len(via),len(via),len({tuple(v[1:3]) for v in vip}),len(screw),b.GetCopperLayerCount(),'match'])
 assert b.GetCopperLayerCount()==4 and not screw
 assert not vip, (d, vip)
 connect[d]=nodes
 if d!='Main':continue
 # Independent connector orientation and bias pin reference from P4 Link R1,
 # transformed into the A5 R3 footprint coordinates.
 for x in read('src/panel-pins.csv'):
  r=x['Ref']
  assert nodes[(r,x['Pin'])]==x['Net'],x
  if r=='J1':
   y=next(v for v in P if v['Ref']==r and v['Pad']==x['Pin'])
   err=math.dist((float(y['local X']),float(y['local Y'])),(float(x['X']),float(x['Y'])))
   assert err<.001,(x,err)
 zones={k:[z for z in b.Zones() if z.GetLayer()==k and net(z)=="GND"] for k in (4,6)}
 assert b.GetCopperLayerCount()==4 and all(z.IsFilled() for g in zones.values() for z in g)
 for o in b.GetTracks():
  if net(o) not in ("CK_P","CK_N","D0_P","D0_N","USB_DP","USB_DM","DBG_DM","DBG_DP") or isinstance(o,p.PCB_VIA):continue
  layer=4 if o.GetLayer()==0 else 6
  a=xy(o.GetStart());u=xy(o.GetEnd());n=math.ceil(math.dist(a,u)/.025)
  for j in range(n):
   x,y=[l+(h-l)*(j+.5)/n for l,h in zip(a,u)]
   vs=[math.dist(xy(v.GetPosition()),(x,y)) for v in via if net(v)==net(o)]
   if not any(z.HitTestFilledArea(layer,p.VECTOR2I(round(1e6*(60+x)),round(1e6*(60+y)))) for z in zones[layer]):
    returns.append([net(o),layer,round(x,4),round(y,4),round(min(vs,default=999),4),int(min(vs,default=999)>.45),math.dist(a,u)/n])
for i in range(1,7):assert connect["Main"]["J2",str(i)]==connect["Rear"]["J2",str(i)]
write('return-void',[['Net','In','X','Y','ownVia_mm','outside_0.45','length_mm']]+sorted(returns))
write('physical',[['Board','refs','sch_pins','physical_pads_inc_drills','used_nets','segments','vias','via_centers_in_pads','near_screw','layers','check']]+summ)
print('pins and copper',summ)
print('reference-plane void total / outside launches in mm',sum(r[-1] for r in returns),sum(r[-1] for r in returns if r[-2]))
