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
  setface('F')
  icon(18.2,16.7,3.9);logo(23.6,17.1,1.88)
  tag(31.6,7.1,'FLOAT 35   /   MAIN   +   A4',1.0,.15)
  tag(31.6,10.2,'DIRECT    /    DUAL BRIDGE',.84)
  tag(5.7,30.3,'LINKS OPEN',.80)
  tag(24.5,28.6,'P4X    /    C6',.8)
  pointer(58.37,22.32,.62,90)
  tag(57.38,22.32,'1',.75)
  line(45,24.85,50.4,24.85,.18);pointer(44.7,24.85,.98,-90)
  tag(47.7,23.2,'FPC',.87,.15)
  setface('B')
  for j,t in enumerate(['G','K','G']):tag(79.25+j*2,4.15,t,.8)
  tag(86.40,2.10,'+',.8)
  for x,t in [(6.95,'+'),(9.25,'T'),(11.55,'-')]:tag(x,3.77,t,.8)
  for i,y in enumerate([9.4,21.4]):
   tag(84.8,y,'J'+str(i+4),.94,.15)
   pointer(83.4,y+1.88,.52,90)
  tag(63,29.05,'TF',.9,.15)
  tag(20,16,'C6',.88)
  return '\n'.join(result)+'\n'
 else:
  setface('F')
  tag(4.6,14.65,'F33   A3',.8,.14)
  tag(18.2,14.86,'5V',.83,.135)
  pointer(8.17,14.85,.62,90)
  setface('B')
  for j,t in enumerate(['G','K','G','+']):tag(9.2+2*j,14.84,t,.84,.14)
  tag(18.0,6.34,'LOCK',.84,.14)
  tag(9.55,12.80,'H01',.8,.14)
 for x,y in pin_dots[s.name].values():dot(x,y,.135)
 return '\n'.join(result)+'\n'
