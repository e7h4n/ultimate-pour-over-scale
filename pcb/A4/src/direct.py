"""Float 35 A4. Place the two OEM sockets directly on B, inner-edge radio at battery end.
All coordinates in mm, looking down on the screen side. Do not populate mapping links by default.
"""
from eda import *
def place(s):
 p=s.parts
 def at(k,x,y):
  p[k].update(x=round(x,4),y=round(y,4))
 def ofs(k,x,y):
  at(k,p[k]['x']+x,p[k]['y']+y)
 # J2 row follows the order of H01 as it approaches the PCB.
 at('J2',4.75,2.1)
 p['J2'].update(w=7.6,h=2.25,p=rot(wires(4,2,1.35,2.25)))
 for k in ['J4','J5']:del p[k]
 s.sec='05    Bridges   /   ratio temperature'
 for i,y in enumerate((9.40,21.40)):
  j=str(i+1);a,b,c,d=['X'+j+'_'+str(k) for k in range(1,5)]
  ps=[pad(t+1,2.4,1.875-1.25*t,1.6,.8) for t in range(4)]+[pad(5,-.5,4.425,3,2.1),pad(6,-.5,-4.425,3,2.1)]
  s.add('J'+str(4+i),'MX1.25-4P','MX4',2.35,y,(5.2,10.15,3.6),ps,[a,b,c,d,'-','-'],'RAW1 RAW2 RAW3 RAW4 MP1 MP2','B',direct=True,desc='R16 pattern. Entry from -X. Check housing, latch and polarity. Pins 5,6 mechanical only.')
  y=round(y+1.20,2) # mapping links remain aligned with ADC row
  for t,(raw,net) in enumerate([(a,'AV3'),(b,'GND'),(b,'P'+j),(c,'P'+j),(c,'GND'),(d,'N'+j)]):
   s.rc('R'+str(121+10*i+t),'DNP 0',3.1,round(y+3.75-1.5*t,2),raw,net,0,'0603','F','Verify pin map first. Normally open. No paste.')
  # Local copper pickoff adjacent to the excitation links. REF pair independent of power distribution.
  q=p['U'+str(13+i)]
  for o,net in enumerate(('GND','AV3')):
   ref='REF'+('N' if o==0 else 'P')+j
   q['ns'][str(15+o)]=ref
   s.add('NT'+str(2*i+o+1),'Kelvin '+ref,'Tie',5.18,y+[2.25,3.75][o],(.24,.59,.01),[pad(1,0,-.175,.24,.24),pad(2,0,.175,.24,.24)],[net,ref],'EX SENSE','F',desc='Copper only. Sense on board side of mapping link.')
  xx=10.65;yy=10.85+i*12.4
  at('U'+str(13+i),xx,yy)
  for off,(dx,dy) in enumerate([(-4.17,-1.95),(0,-5.34),(-4.17,-4.15),(-5.34,-4.15),(4.22,-.65),(4.22,-2.68),(-4.17,2.05),(4.22,1.40)]):
   k='C'+str(100+i*8+off)
   at(k,xx+dx,yy+dy)
   if off==3:
    p[k]['side']='F'
    at(k,7.52,yy-4.15)
  for m in [0,1]:at('R'+str(82+i*2+m),xx-2+4*m,yy-5.34)
  at('R'+str(87+i),12.95,yy+4.60)
 at('FB3',9.1,30.75);at('C91',9.1,29.3);at('C90',11.18,30.0);at('TP40',5.85,30.4)
 at('R86',13.1,29.0)
 # Move the entire C6 radio to the region formerly used by the bridge ADCs.
 at('U3',65.55,3.45)
 for t,k in enumerate('C82 C83 R60 C84'.split()):at(k,73.0+1.25*(t%2),5.30+2.6*(t//2))
 for t,k in enumerate('R61 R62 R71 R72 R73 R74 R75'.split()):
  at(k,*[(59.4,12.6),(64.05,12.91),(61.4,12.6),(65.35,12.65),(66.63,12.75),(67.87,12.75),(69.12,12.75)][t])
 for i in range(5):at('TP'+str(i+20),76.5+i*1.8,4.95)
 # The speaker is on this end of the product. Keep both BTL traces and wiring at this end.
 for k in 'C20 C21 U15 R20 R21 C22 C23 FB1 FB2 J7'.split():ofs(k,68.55,-7.75)
 p['J7']['desc']='Floating BTL. Route to speaker down battery side.'
 p['J2']['desc']='H01 from rear. Four parallel wires, positions 4 3 2 1 in increasing local X.'
 s.parts=dict(sorted(p.items(),key=lambda a:a[1]['sec']))
