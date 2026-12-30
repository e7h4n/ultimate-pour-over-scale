"""One printable ink, no decorative copper. All coordinates in board-local millimetres.
Logo shapes are custom geometry. Back artwork is defined while looking at B, then mirrored."""
import math
pin_dots={'Main':{'U4':(26.30,15.05),'U5':(23.20,14.10),'U6':(16.75,22.70),'U7':(29.80,19.10),'U1':(49.40,20.30),'U2':(39.30,19.15),'U3':(72.80,2.15),'U11':(55.05,5.20),'U8':(43.15,3.85),'U9':(37.25,7.90),'Q1':(49.00,2.15),'U10':(49.70,15.25),'U12':(64.40,4.95),'U13':(20.60,16.40),'U14':(9.80,16.40),'U15':(74.45,16.45)},'Rear':{'D1':(7.50,11.30),'D2':(5.35,10.35),'D3':(7.85,10.35)}}
from eda import pt,f
def legend(s):
 result=[]
 def setface(front):
  nonlocal L,side
  side=front;L='(layer "'+side+'.SilkS")'
 side='F';L=''
 def P(x,y):return pt(x if side=='F' else s.W-x,y)
 def line(x,y,u,v,w=.14):
  result.append(f'(gr_line(start {P(x,y)})(end {P(u,v)})(stroke(width {f(w)})(type default)){L})')
 def path(*ps,w=.14):
  for a,b in zip(ps,ps[1:]):line(*a,*b,w)
 def fill(ps):
  result.append('(gr_poly(pts'+''.join('(xy '+P(x,y)+')' for x,y in ps)+')(stroke(width 0)(type default))(fill solid)'+L+')')
 def dot(x,y,r=.20):
  result.append(f'(gr_circle(center {P(x,y)})(end {P(x+r,y)})(stroke(width .10)(type default))(fill solid){L})')
 def ring(x,y,r,w=.14):
  result.append(f'(gr_circle(center {P(x,y)})(end {P(x+r,y)})(stroke(width {w})(type default))(fill none){L})')
 def tag(x,y,t,h=.8,w=.13,ratio=.90):
  h=max(h,.80);w=max(w,.12)
  result.append(f'(gr_text "{t}"(at {P(x,y)}){L}(effects(font(size {f(h)} {f(h*ratio)})(thickness {f(w)}))'+('(justify mirror)' if side=='B' else '')+'))')
 def pointer(x,y,size=.54,angle=0):
  c=math.cos(math.radians(angle));b=math.sin(math.radians(angle))
  fill([(x+size*(i*c-j*b),y+size*(j*c+i*b)) for i,j in [(0,-.55),(.55,.4),(-.55,.4)]])
 def stroke(x,y,k,pts,w):
  path(*[(x+a*k,y+b*k) for a,b in pts],w=k*w)
 def arc(x,y,r,a,b):
  return [(x+r*math.cos(math.radians(a+(b-a)*i/24)),y+r*math.sin(math.radians(a+(b-a)*i/24))) for i in range(25)]
 def icon(x,y,h):
  # One suspended drop above two staggered water lines
  pts=arc(.5,.44,.248,-36,216)+[(.5,-.08)]
  fill([(x+h*u,y+h*v) for u,v in pts])
  stroke(x,y,h,[(.04,.84),(.96,.84)],.083)
  stroke(x,y,h,[(.26,1.04),(.74,1.04)],.083)
 def logo(x,y,h):
  # Geometric monoline wordmark. x is the left of F. Width 6.53 h.
  def pen(pos,*pts,d=.144):stroke(x+pos*h,y,h,pts,d)
  pen(0,(0,1),(0,0),(.59,0))
  pen(0,(0,.45),(.46,.45))
  pen(.87,(0,0),(0,1),(.53,1))
  pen(1.56,*arc(.39,.39,.39,180,360),*arc(.39,.61,.39,0,180),(0,.39))
  pen(2.57,(0,1),(.37,0),(.45,0),(.82,1))
  pen(2.57,(.13,.69),(.69,.69))
  pen(3.51,(0,0),(.74,0));pen(3.51,(.37,0),(.37,1))
  for off in [4.79]:
   pen(off,(.018,0),(.599,0),(.26,.399),*arc(.333,.70,.30,-101,156),d=.148)
  pen(5.77,(.585,0),(.065,0),(.05,.44),(.20,.395),(.34,.395),*arc(.34,.6975,.3025,-90,155),d=.148)
 def rail(x,y,n):
  for i in range(n+1):
   L=1.18 if i%10==0 else .82 if i%5==0 else .38
   line(x+i,y,x+i,y+L,.18 if i%5==0 else .12)
   if i%10==0:tag(x+i,y+2.24,str(i),.78,.125)
 def brackets(x,y,u,v,a=1.25):
  for i,I in [(x,1),(u,-1)]:
   for j,J in [(y,1),(v,-1)]:path((i+a*I,j),(i,j),(i,j+a*J))
 if s.main:
  # Service side. Channel order describes hardware, not the calibrated load.
  setface('F')
  for i,y in enumerate((4.65,16.65)):
   tag(3.1,y,'CH '+str(i+1),.84,.14)
   line(5.7,y,10.55,y)
   for j in range(6):line(1.12,y+2.20+1.50*j,1.49,y+2.20+1.50*j)
  line(12.315,4.65,12.315,30.4)
  tag(6.2,30.55,'LINKS OPEN',.82,.14)
  icon(14.55,17.00,4.05);logo(20.05,16.67,1.85)
  tag(25.95,20.34,'A5 R3   /   P4X   C6',.8,.13)
  tag(10.25,1.92,"USB 6P",.82)
  tag(16.9,1.92,"NTC",.82)
  # Always-on supply and switched NFC supply.
  path((22.6,5.25),(22.6,14.30),(29.93,14.30),w=.12)
  path((30.88,14.18),(35.9,14.18),(35.9,11.1),w=.12)
  path((38.6,14.30),(46.4,14.30),(46.4,5.25),w=.12)
  tag(24.75,12.85,'NFC')
  tag(41.75,13.0,'AON')
  # Battery through-pins, same sequence as J3.1–3.
  for x,t in zip((76.05,78.05,80.05),('+','T','-')):tag(x,9.15,t,.84,.14)
  tag(78.05,12.80,'BAT',.88,.14)
  line(74.8,12.80,76.15,12.80);line(79.95,12.80,81.3,12.80)
  # Panel and touch. Arrow shows flex exit, triangle marks pin 1.
  line(51.8,15.1,51.8,20.78)
  line(53.3,21.82,57.9,21.82)
  path((52.25,23.15),(52.25,30.5),(55.5,30.5))
  line(64.9,21.82,71.7,21.82)
  tag(68.3,23.1,'TOUCH')
  pointer(58.59,22.95,.62,90)
  tag(57.54,22.95,'1',.80)
  line(44.7,24.62,50.4,24.62,.14);pointer(44.16,24.62,.98,-90)
  tag(46.17,23.25,'FPC',.87,.15)
  setface('B')
  # Audio, C6, logic supplies, panel bias and service controls.
  line(14.40,8.8,14.40,14.31)
  path((10.2,31.4),(10.2,14.31),(30.18,14.31))
  line(30.18,7.65,30.18,18.48)
  line(30.18,11.50,48.5,11.50,.12)
  for i in range(5):line(.63,5.5+i*1.63,1.04,5.5+i*1.63)
  tag(2.2,14.27,"DBG",.80)
  tag(6.25,21.1,'SPK',.82,.14)
  tag(17.35,17.25,'LDO',.86,.14)
  line(19.55,17.25,21.5,17.25)
  path((10.2,20.05),(25.65,20.05),(25.65,26.3),(35.7,26.3))
  tag(6.25,24.0,'BIAS',.86,.14)
  line(8.69,24,9.68,24)
  for x,t in ((12.5,'G'),(15.2,'+'),(21.3,'-'),(24,'S')):tag(x,31.58,t,.8,.12)
  tag(33.2,28.01,'BOOT',.8)
  tag(27.8,28.01,'RST',.8)
  # NFC and removable storage. NFC connector J9 pin 1 is GND.
  dot(58.10,10.0,.15)
  for x,y,t,a,b in ((53.88,3.42,'NFC',48.62,59.14),(63.2,29.05,'TF',55.85,70.55)):
   tag(x,y,t,.9,.15)
   line(a,y,x-2.1,y);line(x+2.1,y,b,y)
  line(54.70,16.05,54.70,22.1);line(54.70,26.10,54.70,28.50);line(54.70,29.6,54.70,31.4)
  # Paired converters, identical pitch on the mechanical sensor inputs.
  line(71.49,13.72,71.49,19.00);line(71.49,26.12,71.49,31.4)
  for i,y in enumerate((15.60,28.00)):
   line(75.6,y,76.3,y)
   tag(78.7,y,'CH '+str(i+1),.84,.14)
   line(81.1,y,81.8,y)
  return '\n'.join(result)+'\n'
 else:
  setface('F')
  tag(5.50,14.65,'F35  A5',.8,.14)
  tag(13.60,13.6,'USB FS',.72,.13)
  pointer(9.20,11.85,.6,90)
  setface('B')
  tag(18.0,6.34,'LOCK',.84,.14)
  tag(18.5,14.0,'H01  6P',.79,.13)
 return '\n'.join(result)+'\n'
