import os,sys,math,json,csv,uuid,re
from pathlib import Path
from collections import defaultdict,Counter
import ezdxf
from vias import DRILL, LANDS, drill
from thermal import SPLITS, paste_windows
base=Path(__file__).resolve().parents[1];src=base/'src'
mechanical=base.parents[1]/'mechanical'
models=mechanical/'PCB-A5-R4E'
def uid(s):return str(uuid.uuid5(uuid.NAMESPACE_URL,'Float33/'+str(s)))
def f(x):return str(round(x,5))
def xy(x,y):return f(x)+' '+f(y)
def pt(x,y):return xy(x+60,y+60)
def write(p,t):Path(p).write_text(t+'\n')
def table(p,rows):
 with open(p,'w',encoding='utf-8-sig') as out:csv.writer(out).writerows(rows)
def outline(main):
 E=[]
 if main:
  # Float 35 C5.4: 87.0 x 32.5 mm + 1.4mm aligned FPC U-slot (x=[52.4,53.8]) + right-edge bottom-up notch (x<=84.4 for y>=7.5)
  E=[
   [[0.0, 30.5], [0.585786, 31.914214], [2.0, 32.5]],
   [[2.0, 32.5], [51.9, 32.5]],
   [[51.9, 32.5], [52.253553, 32.353553], [52.4, 32.0]],
   [[52.4, 32.0], [52.4, 22.1]],
   [[52.4, 22.1], [53.1, 21.4], [53.8, 22.1]],
   [[53.8, 22.1], [53.8, 32.0]],
   [[53.8, 32.0], [53.946447, 32.353553], [54.3, 32.5]],
   [[54.3, 32.5], [83.4, 32.5]],
   [[83.4, 32.5], [84.107107, 32.207107], [84.4, 31.5]],
   [[84.4, 31.5], [84.4, 8.3]],
   [[84.4, 8.3], [84.634315, 7.734315], [85.2, 7.5]],
   [[85.2, 7.5], [86.2, 7.5]],
   [[86.2, 7.5], [86.765685, 7.265685], [87.0, 6.7]],
   [[87.0, 6.7], [87.0, 2.0]],
   [[87.0, 2.0], [86.414214, 0.585786], [85.0, 0.0]],
   [[85.0, 0.0], [2.0, 0.0]],
   [[2.0, 0.0], [0.585786, 0.585786], [0.0, 2.0]],
   [[0.0, 2.0], [0.0, 30.5]],
   [[24.75, 2.8], [24.75, 2.2]],
   [[27.05, 2.2], [25.9, 1.05], [24.75, 2.2]],
   [[27.05, 2.2], [27.05, 2.8]],
   [[24.75, 2.8], [25.9, 3.95], [27.05, 2.8]],
   [[83.15, 2.8], [83.15, 2.2]],
   [[85.45, 2.2], [84.3, 1.05], [83.15, 2.2]],
   [[85.45, 2.2], [85.45, 2.8]],
   [[83.15, 2.8], [84.3, 3.95], [85.45, 2.8]],
  ]
 else:
  last=(12.1,3.8)
  def go(x,y,*m):
   nonlocal last
   E.append([last,*([m] if m else []),(x,y)]);last=(x,y)
  go(12.1,.4);go(12.5,0,12.217157,.117157);go(23.9,0);go(24.3,.4,24.182843,.117157);go(24.3,3.933975);go(24.8,4.8,24.666025,4.3);go(24.8,15.6);go(23.8,16.6,24.507107,16.307107);go(1,16.6);go(0,15.6,.292893,16.307107);go(0,4.8);go(1,3.8,.292893,4.092893);go(12.1,3.8)
  for x,y in [(11,8.7),(22.5,14)]:
   last=(x-1.15,y-.3)
   go(x-1.15,y+.3)
   go(x+1.15,y+.3,x,y+1.45)
   go(x+1.15,y-.3)
   go(x-1.15,y-.3,x,y-1.45)
 return E
class Board:
 def __init__(s,name):
  s.dir=base/name
  layout=json.loads((s.dir/'layout.json').read_text())
  assert layout['name']==name and layout['main']==(name=='Main')
  assert len(layout['layers'])==4
  assert layout['edges']==json.loads(json.dumps(outline(layout['main'])))
  s.__dict__.update(layout)
 def save(s,routes):
  (s.dir/'Float.pretty').mkdir(parents=True,exist_ok=True)
  for t in ['fp','sym']:
   write(s.dir/(t+'-lib-table'),f'({t}_lib_table (lib (name "Float")(type "KiCad")(uri "${{KIPRJMOD}}/Float.'+('pretty' if t=='fp' else 'kicad_sym')+'")(options "")(descr "Float 35")))')
  lands = LANDS[s.name]
  rules = dict(min_clearance=.1, min_copper_edge_clearance=.25, min_hole_clearance=.15,
               min_hole_to_hole=.22, min_track_width=.1, min_through_hole_diameter=DRILL,
               min_via_annular_width=.065 if s.main else .1, min_via_diameter=min(lands))
  default = dict(name='Default', clearance=.1, track_width=.12, via_diameter=max(lands),
                 via_drill=DRILL, diff_pair_gap=.242, diff_pair_width=.108)
  pro = dict(meta={'filename':s.name+'.kicad_pro','version':1},
             board={'design_settings':{'meta':{'version':2},'rules':rules}},
             net_settings={'meta':{'version':3},'classes':[default]})
  write(s.dir/(s.name+'.kicad_pro'),json.dumps(pro,indent=2))
  table(s.dir/'BOM.csv',[['Ref','Value / MPN','Land','Face','X','Y','W','D','Zmax_nom','Function','Review']]+[[r,*[d[k] for k in ['val','pkg','side','x','y','w','h','z','sec','desc']]] for r,d in s.parts.items()])
  table(s.dir/'Pins.csv',[['Ref','Pad','Signal','Net','Face','local X','local Y']]+[[r,i,d['pn'].get(i,''),d['ns'].get(i,'-'),d['side'],f(d['x']+x),f(d['y']+y)] for r,d in s.parts.items() for i,x,y,*_ in d['p']])
  sch(s);pcb(s,routes)
def props(r,v,fp,x,y):
 t=''
 for i,(k,z) in enumerate([('Reference',r),('Value',v),('Footprint',fp),('Datasheet','')]):
  t+=f'(property "{k}" "{z}" (id {i})(at {xy(x,y+i*2.54)} 0)(effects(font(size {1.27 if i else 1.52} {1.27 if i else 1.52})){" hide" if i>1 else ""}))'
 return t
def sch(s):
 name=s.name;root=uid(name);lib=[];items=[];L=1.27
 rev='R4E-C5' if s.main else 'R3'
 # group by function with standalone net labels
 def title(txt,x,y,sz):
  items.append(f'(text "{txt}" (at {xy(x,y)} 0)(effects(font(size {sz} {sz})(thickness {sz*.16}))(justify left))(uuid {uid(name+txt)}))')
 title('FLOAT    /    35     +     '+name.upper()+'     /     ELECTRICAL REVIEW     A5 '+rev,18,17,4)
 title('PRELIMINARY    •    MATCH LABELS BY NAME    /    NO RELEASE FOR FABRICATION',18,25,1.65)
 if s.main:
  notes=["BRING-UP    /    DISCONNECT PANEL AND CELL", "01   No cell or display. Verify grounds and F2. Feed protected simulator at J3.", "02   Check SYS (D1/Q3, R14=2k/C4=1u) with switch open. Then RUN, VAON (U9 RY3430), P4_EN, V33 (Q4/Q6 soft-start), HP (U10), PSRAM, FLASH, PHY.", "03   Check pull-down on BIAS (U1.55/R33). Verify LDO order (U4/U5 RT9193-30GB) with panel disconnected.", "04   Measure TP2 / TP3 with dummy loads only. Confirm discharge before mating.", "05   C5.6 Bottom J1 via 1.40 mm front-open slot (87 x 32.5 mm). Display rails directly connected.", "06   Require Sleep Out, status 98h, C2=0Bh and four fresh TE after Display On.", "", "CONNECTIVITY    /    MAIN TO REAR", "H01   1:1    J2.1 GND   J2.2 VBUS   J2.3 GND", "J2.4 D+    J2.5 D-    J2.6 KEY_N  /  no CC on cable", "J3.1 protected +    J3.2 return (TC4056A TEMP=GND)", "J4 / J5   OEM 4P. Verify E+, S+, E-, S- before connecting. U13/U14 CS1237-SO.", "J6   External NTC -> IO17 (ADC1_CH1).    VSENSE (RUN/2) -> IO16 (ADC1_CH0).    A1_CK -> IO1, A1_RDY -> IO39.", "J7   Floating BTL - and + direct from NS4168 (U15, CTRL=3.3V Right Ch).", "", "BUS OWNERSHIP", "U2 W25Q128JVSIQ / 16 MiB. Boot + logs. 3.3 V. QE fixed.", "U3 ESP32-C6-MINI-1-N4. P4 slot 1 IO45..48 D0..3, IO49 CLK, IO50 CMD.", "C6 IO0 TP_INT, IO1 P4_EN, IO14 OFF_OK / P4 IO33.", "H08 passive antenna. J9 pin 1 NFC_ANT2, pin 2 NFC_ANT1. SYS remains live.", "", "USB   /   SERIAL AND JTAG", "IO25 = D+   IO24 = D-   Full speed only.", "Hold SW2 (BOOT), pulse SW3 (RESET), release SW2.", "GPIO36 must remain high. Check before connecting USB.", "GPIO6 NC (U7 removed; U1.55 drives BIAS directly). VDDO_FLASH from U1.71 to U1.30 and U2.8."]
 else:
  notes=["REAR   /   H01   6-PIN   1:1", "J2.1 GND    J2.2 VBUS   J2.3 GND","J2.4 USB D+   J2.5 USB D-   J2.6 KEY_N", "Paired with A5 main only.", "", "TYPE-C   /   5 V   +   USB 2.0 FS","CC1 and CC2 have independent 5k1 Rd.","A6 + B6 to D+    A7 + B7 to D-","No PD. Do not connect external VBUS sources.", "Check SW1 2-4 closes only in LOCK.", "Try both orientations under current limit."]
 for j,t in enumerate(notes):
  if t:title(t,975 if s.main else 182,50+j*8,2.25 if j==0 or not notes[j-1] else 1.7)
 h=622 if s.main else 140;paper='A0' if s.main else 'A4';col=0;y=0;last=None
 for r,d in s.parts.items():
  ns=d['ns'];n=(len(ns)+1)//2;step=2 if len(ns)>2 else 1;H=(n-1)*step+3;sec=d['sec']
  if last!=sec and y and s.main:col+=1;y=0
  if y+H+9>h:col+=1;y=0
  x=(52+col*92)*L
  if not y:
   title(sec+('   / cont. '+str(col) if last==sec else ''),x-48,38,2.32)
   y=35
  last=sec
  cy=(y+5+(n-1)*step/2)*L
  fp='Float:'+r+'_'+d['pkg']
  a=f'(symbol "Float:{r}" (pin_names(offset 0.635))(in_bom yes)(on_board yes)'+props(re.match('[A-Z]+',r)[0],r,fp,0,-5)
  b=f'(symbol (lib_id "Float:{r}") (at {xy(x,cy)} 0)(unit 1)(in_bom yes)(on_board yes)(dnp {"yes" if "DNP" in d["val"] or r in ("R31","R32") else "no"})(uuid {d["id"]})'+props(r,d['val'],fp,x,y*L)
  small=len(ns)<=2 and r[0] in 'CR'
  wd=3 if small else 11
  hh=(n-1)*step/2+1
  g=f'(rectangle(start {xy(-wd*L,hh*L)})(end {xy(wd*L,-hh*L)})(stroke(width 0.21)(type default))(fill(type background)))'
  if small and r[0]=='C':g=''.join(f'(polyline (pts (xy {q*wd*L} 0)(xy {q*.54} 0)(xy {q*.54} 1.35)(xy {q*.54} -1.35))(stroke(width .24)(type default))(fill(type none)))' for q in [-1,1])
  a+=f'(symbol "{r}_0_1"{g})(symbol "{r}_1_1"'
  for j,(i,net) in enumerate(ns.items()):
   u=-1 if j<n else 1;ang=0 if u<0 else 180;dy=((n-1)/2-j%n)*step*L
   px=(wd+3)*L*u;lbl=d['pn'].get(i,'~')
   kind='passive'
   if lbl.startswith('>'):kind='output';lbl=lbl[1:]
   elif lbl.startswith('<'):kind='input';lbl=lbl[1:]
   elif lbl.startswith('='):kind='bidirectional';lbl=lbl[1:]
   elif lbl.startswith('!'):kind='open_collector';lbl=lbl[1:]
   a+=f'(pin {kind} line(at {xy(px,dy)} {ang})(length 3.81)(name "{lbl}"(effects(font(size 1 1))))(number "{i}"(effects(font(size .91 .91)))))'
   b+=f'(pin "{i}"(uuid {uid(name+r+"p"+i)}))'
   xx=x+px;yy=cy-dy;tag=uid(name+r+'n'+i)
   if net=='-':items.append(f'(no_connect(at {xy(xx,yy)})(uuid {tag}))')
   else:
    xx2=xx+u*5.08
    items.append(f'(wire(pts(xy {xy(xx,yy)})(xy {xy(xx2,yy)}))(stroke(width 0)(type default))(uuid {uid(tag)}))')
    items.append(f'(label "{net}"(at {xy(xx2,yy)} {180-ang})(effects(font(size 1.18 1.18))(justify {"right" if u<0 else "left"} bottom))(uuid {tag}))')
  lib.append(a+'))');items.append(b+f'(instances(project "{name}"(path "/{root}"(reference "{r}")(unit 1)))))')
  y+=H+6
 print(name,len(s.parts),'parts',col+1,'columns')
 assert col < (10 if s.main else 3)
 write(s.dir/'Float.kicad_sym','(kicad_symbol_lib(version 20220914)(generator float33)\n'+'\n'.join(lib).replace('(symbol "Float:','(symbol "')+')')
 write(s.dir/(name+'.kicad_sch'),f'(kicad_sch(version 20230121)(generator eeschema)(uuid {root})(paper "{paper}")(title_block(title "Float 35 / {name}")(rev "A5-{rev}"))(lib_symbols\n'+'\n'.join(lib)+')\n'+'\n'.join(items)+f'(sheet_instances(path "/"(page "1"))))')
def full(n):return n if n.startswith("unconnected-") else "/"+n
def mod(s,r,d,lib=False):
 B=d['side']=='B' and lib;sign=-1 if B else 1
 l='F' if lib else d['side'];key=r+'_'+d['pkg']
 t=f'(footprint "{key}"(version 20221018)(generator pcbnew)(layer "F.Cu")' if lib else f'(footprint "Float:{key}"(layer "{l}.Cu")(tstamp {uid(d["id"])})(at {pt(d["x"],d["y"])})(path "/{d["id"]}")'
 t+='(attr '+('through_hole' if any(i[-1] and i[0] for i in d['p']) else 'smd dnp' if 'DNP' in d['val'] or r in ('R31','R32') else 'smd')+')'
 if d['pkg']=='Tie':
  t+='(net_tie_pad_groups "1,2")(fp_line(start 0 -.080)(end 0 .080)(stroke(width .16)(type default))(layer "F.Cu"))'
 for fld,v,dy in [('reference',r,0),('value',d['val'],.9)]:
  t+=f'(fp_text {fld} "{v}"(at 0 {sign*dy})(layer "{l}.Fab") {"hide" if dy or d["w"]<1.8 else ""}(effects(font(size .52 .52)(thickness .085))'+('(justify mirror)' if l=='B' else '')+'))'
 w=d['w']/2;h=d['h']/2
 t+=f'(fp_rect(start {xy(-w,-h)})(end {xy(w,h)})(stroke(width .05)(type default))(fill none)(layer "{l}.Fab"))'
 if d['pkg'] not in ['Probe','Tie','0402','0603','0805','1206']:
  pp=next(q for q in d['p'] if q[0] in ['1','A1B12'])
  a=pp[1];b=sign*pp[2];t+=f'(fp_circle(center {xy(a,b)})(end {xy(a+.15,b)})(stroke(width .07)(type default))(fill solid)(layer "{l}.Fab"))'
 if d['z']>.05 and d['pkg']!='Wire' and r not in ('R31','R32') and 'DNP' not in d['val']:
  t+=f'(model "${{KIPRJMOD}}/Bodies/{key}.step"(offset(xyz 0 0 0))(scale(xyz 1 1 1))(rotate(xyz 0 0 0)))'
 for i,x,y,w,h,dr in d['p']:
  nn=d['ns'].get(i,'-')
  if i and nn=='-':
   lbl=d['pn'].get(i,'').lstrip('<>=!')
   nn='unconnected-('+r+'-'+(lbl+'-' if lbl else '')+'Pad'+i+')'
  net='' if lib or not i else f'(net {s.nets[nn]} "{full(nn)}")'
  drill=''
  if dr:
   typ=('thru_hole' if i else 'np_thru_hole')+(' oval' if isinstance(dr,(tuple,list)) or (w!=h and i) else ' circle')
   drill='(drill '+('oval '+xy(*dr) if isinstance(dr,(tuple,list)) else str(dr))+')';ls='"*.Cu" "*.Mask"'
  else:
   typ='smd rect';ls=f'"{l}.Cu" "{l}.Mask"'
   if d['pkg']=='Tie':ls=f'"{l}.Cu"'
   elif s.main and (r,i) in [('U16','11'),('U17','7')]:
    # TI DSK0010A and DRV0006D, two windows per EP. Rectangular apertures.
    a,b=(1.13,.89) if r=='U16' else (1.,.7)
    for delta in [-1,1]:
     t+=f'(pad "" smd rect(at {xy(x,sign*(y+delta*(h-b)/2))})(size {xy(a,b)})(layers "{l}.Paste"))'
   elif r=='U9' and i=='15' and w<.30:ls+=f' "{l}.Paste"'
   elif s.main and r in SPLITS and i==SPLITS[r][0] and w>=.50:
    for px,py,pw,ph in paste_windows(x,y,w,h):
     t+=f'(pad "" smd rect(at {xy(px,sign*py)})(size {xy(pw,ph)})(layers "{l}.Paste"))'
   elif 'DNP' not in d['val'] and r not in ('R31','R32') and d['pkg'] not in ('Probe','Wire','Tail') and not (i in ['105','11','15','17'] and w>=1.1 and r.startswith('U') and h>1.09):ls+=f' "{l}.Paste"'
   elif r.startswith('U'):
    nx=max(1,round(w/1.25));ny=max(1,round(h/1.25))
    for k in range(nx):
     for j in range(ny):
      t+=f'(pad "" smd rect(at {xy(x+w*((k+.5)/nx-.5),sign*(y+h*((j+.5)/ny-.5)))})(size {xy(.84*w/nx,.84*h/ny)})(layers "{l}.Paste"))'
  if d['pkg']=='MX4':
   typ='smd roundrect';ls+=') (roundrect_rratio '+str(.25 if int(i)<5 else .119048)
  t+=f'\n(pad "{i}" {typ}(at {xy(x,sign*y)})(size {xy(w,h)}){drill}(layers {ls}){net})'
 return t+')'
def stack():
 ds=[.080,1.334,.080]
 ls=['F.Cu']+['In'+str(i)+'.Cu' for i in range(1,len(ds))]+['B.Cu']
 text='(stackup (layer "F.SilkS" (type "Top Silk Screen")(color "#F8F4DDFF")) (layer "F.Paste" (type "Top Solder Paste"))(layer "F.Mask" (type "Top Solder Mask")(color "#143938F0")(thickness 0.015)(epsilon_r 3.4))'
 for i,n in enumerate(ls):
  t=.035 if n in ['F.Cu','B.Cu'] else .018
  text+=f'(layer "{n}" (type "copper")(thickness {t}))'
  if i<len(ds):
   typ='core' if i%2 else 'prepreg'
   text+=f'(layer "dielectric {i+1}" (type "{typ}")(thickness {ds[i]})(material "FR4")(epsilon_r 4.15)(loss_tangent 0.018))'
 text+='(layer "B.Mask"(type "Bottom Solder Mask")(color "#143938F0")(thickness 0.015)(epsilon_r 3.4))(layer "B.Paste"(type "Bottom Solder Paste"))(layer "B.SilkS"(type "Bottom Silk Screen")(color "#F8F4DDFF")) (copper_finish "OSP")(dielectric_constraints yes))'
 return text
def pcb(s,routes):
 inn=2
 layers='(0 "F.Cu" signal)'+''.join(f'({i} "In{i}.Cu" signal)' for i in range(1,inn+1))+'(31 "B.Cu" signal)'+''.join(f'({i} "{k}" user)' for i,k in enumerate(['B.Adhes','F.Adhes','B.Paste','F.Paste','B.SilkS','F.SilkS','B.Mask','F.Mask','Dwgs.User','Cmts.User','Eco1.User','Eco2.User','Edge.Cuts','Margin','B.CrtYd','F.CrtYd','B.Fab','F.Fab'],32))
 origin='(aux_axis_origin 60 92.5)' if s.main else ''
 title='(title_block(title "Float 35 / Main")(rev "A5-R4E-C5.6"))' if s.main else ''
 t=f'(kicad_pcb(version 20221018)(generator pcbnew)(general(thickness 1.6))(paper "A4"){title}(layers {layers})(setup{origin}{stack()}(pad_to_mask_clearance 0))\n'
 t+=''.join(f'(net {i} "{full(n)}")\n' for n,i in s.nets.items() if i)
 for e in s.edges:
  t+=('(gr_line' if len(e)==2 else '(gr_arc')+f'(start {pt(*e[0])})'+(f'(mid {pt(*e[1])})' if len(e)>2 else '')+f'(end {pt(*e[-1])})(stroke(width .05)(type default))(layer "Edge.Cuts"))\n'
 from silk import legend
 if s.main:
  from esp32_p4x import block
  t+=block()
 t+=legend(s)
 for text,x,y,l,size in s.texts:
  t+=f'(gr_text "{text}"(at {pt(x,y)})(layer "{l}.SilkS")(effects(font(size {size} {size})(thickness .11))'+('(justify mirror)' if l=='B' else '')+'))'
 for r,d in s.parts.items():
  t+=mod(s,r,d)+'\n';write(s.dir/'Float.pretty'/(r+'_'+d['pkg']+'.kicad_mod'),mod(s,r,d,True))
 for n,L,x,y,u,v,w in routes:
  if L==-1:t+=f'(via(at {pt(x,y)})(size {w})(drill {drill(s.name, w)})(layers "F.Cu" "B.Cu")(net {s.nets[n]}))\n'
  else:t+=f'(segment(start {pt(x,y)})(end {pt(u,v)})(width {w})(layer "{s.layers[L]}")(net {s.nets[n]}))\n'
 # Link each pair of possible bridge returns next to the selector pads
 # via the existing return holes. Stop above the adjacent AV3 feed.
 returns=dict(bridge1=(0.35, 7.3, 6.7, 12.95), bridge2=(0.35, 19.3, 6.7, 24.95))
 for L,n in ([(1,'GND'),(2,'V33'),(2,'SYS'),(2,'AV3'),(2,'HP'),(2,'GND'),(2,'cable'),(2,'bridge1'),(2,'bridge2'),(0,'BAT'),(0,'CELL'),(0,'GND'),(31,'GND'),(31,'HP')] if s.main else [(1,'GND'),(2,'GND')]):
  port=n=="cable"
  bridge=returns.get(n)
  if port or bridge:n="GND"
  if n not in s.nets:continue
  W,H=s.W,s.H;P=[(0,0),(W,0),(W,H),(0,H)]
  layer='F' if L==0 else 'B' if L==31 else 'In'+str(L)
  if n=='BAT':P=[(57.35,2.42),(78.65,2.42),(79.45,1.2),(80.85,1.2),(80.85,3.3),(79.6,4.62),(58.4,4.62),(57.35,3.57)]
  if n=='CELL':P=[(42.9,4.55),(46.25,1.65),(55,1.65),(55.1,4.65),(48.2,4.65),(46.7,6.15),(42.9,6.15)]
  if n=='AV3':P=[(.35,4.2),(15.55,4.2),(15.55,32.1),(.35,32.1)]
  if n=='SYS':P=[(30,0),(58,0),(58,11.1),(30,11.1)]
  if n=='HP':P=[(32,13.5),(45.95,13.5),(45.95,22),(47.15,23.2),(47.15,28.2),(50.85,28.2),(50.85,32.5),(32,32.5)]
  # Back copper reinforces the shared feed and the south arm. Keep the
  # EP and ground reference free, and leave the F.Cu USB corridor unchanged.
  if n=='HP' and L==31:
   P=[(41.1,16.4),(43.9,16.4),(45.2,17.7),(45.2,18.4),(46.88,19.5),(46.88,20.45),(46.56,20.77),
      (46.56,29.6),(46.1,30.38),(44.2,30.38),(44.2,29.713),(45.862,29.713),
      (45.862,21.53),(44.69,20.35),(42.22,20.35),(42.22,18.7),(41.1,17.58)]
  if n=='GND' and L==2 and s.main:P=[(46.6,23.1),(52.10,23.1),(52.10,27.9),(48.85,27.9),(48.85,28.95),(48.23,29.57),(48.23,30.71),(47.34,31.60),(46.04,31.60),(46.04,30.67),(46.60,30.11)]
  if port:P=[(5.6,.30),(81,.30),(81,1.26),(44.48,1.26),(44.48,1.55),(39.,1.55),(39.,2.4),(28.1,2.4),(28.1,3.94),(19.1,3.94),(19.1,5.2),(13.25,5.2),(13.25,6.72),(5.6,6.72)]
  if n=='GND' and L in (0,31) and s.main:
   P=[(0,0),(W,0),(W,H),(0,H),(0,6.16),(6.05,6.16),(6.05,5.91),(0,5.91)]
  if bridge:
   left,top,right,bottom=bridge
   P=[(left,top),(right,top),(right,bottom),(left,bottom)]
  prio=0 if (n=='V33' or n=='GND' and L!=2) else 4 if n=='GND' else 2
  hp_back=n=="HP" and L==31
  if hp_back:prio=3
  t+=f'(zone(net {s.nets[n]})(net_name "{full(n)}")(layer "{layer}.Cu")(hatch edge .5)(priority {prio})(connect_pads yes(clearance {.105 if n=="GND" else .102 if hp_back else .14}))(min_thickness {.102 if n=="GND" else .102 if hp_back else .12})(fill yes(thermal_gap .3)(thermal_bridge_width .3))(polygon(pts '+''.join(f'(xy {pt(*p)})' for p in P)+')))'
 write(s.dir/(s.name+'.kicad_pcb'),t+')')
