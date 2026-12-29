"""A2 artwork-side ECO. Coordinates are local top-view mm. Fixed banks follow circuit functions."""
from eda import *
import itertools
def align(s):
 p=s.parts
 def site(refs,x,y,dx=0,dy=0,axis='',flip=''):
  for i,r in enumerate(refs.split()):
   d=p[r];d['x']=round(x+i*dx,4);d['y']=round(y+i*dy,4)
   if axis:
    assert len(d['p'])==2 and d['pkg'] in ['0402','0603','0805','1206','SOD523']
    if (d['w']>d['h'])!=(axis=='H'):
     d['w'],d['h']=d['h'],d['w']
     d['p']=rot(d['p'],1,False)
    if flip and ((d['p'][0][1 if axis=='H' else 2]>0)!=(flip[i%len(flip)]=='+')):d['p']=rot(d['p'],2,False)
 def H(refs,x,y,dx=0,dy=0,flip=''):site(refs,x,y,dx,dy,'H',flip)
 def V(refs,x,y,dx=0,dy=0,flip=''):site(refs,x,y,dx,dy,'V',flip)
 if not s.main:
  V('D3 D2',16.95,8.95,2.5)
  H('C1',18.2,11.30)
  site('D1',15.45,11.30)
  s.texts=[]
  return
 # Two identical TSSOP instrument channels, column pitch 10.80 mm.
 for m,x in enumerate([69.3,80.1]):
  def caps(*j):return ' '.join('C'+str(100+8*m+k) for k in j)
  H('R'+str(82+2*m)+' R'+str(83+2*m),x-2,6.5,4,flip='-+')
  H(caps(1),x,6.5,flip='-')
  V(caps(3,2),x-5.25,8.05,1,flip='++')
  V(caps(0),x-4.25,10.05,flip='+')
  V(caps(6),x-4.25,15,flip='+')
  V(caps(4,7),x+4.25,11.4,0,2.05,flip='+-')
  V(caps(5),x+5.25,11.4,flip='+')
  H('R'+str(87+m),x+2.3,17.4)
 H('R86',74.7,17.4)
 # AV rail entrance below pair of excitation terminals
 H('C91 FB3',60.3,5.7,0,1.5)
 V('C90',62.35,6.45)
 # Matched VIO and VCI switches and pull downs
 H('C34 C36',58.7,13.6,4)
 H('C35 C37',58.7,18.4,4)
 H('R41 R42',58.7,19.4,4)
 p['C70']['side']='F';H('C70',55.25,18.4,flip='+')
 V('R34 R35',58.35,21.1,1.05)
 V('C41',53.9,21.1)
 H('C33',65.85,21.35)
 H('R33',68.9,26.55)
 H('C32',65.7,27.25)
 # Touch strapping + ESD decouplers F
 H('R40 R39 R38 C40 C38',53.8,20.35,2)
 V('C39 R36',63.1,24,0,2)
 H('R37 R43',63.1,29.35,-4.4)
 # 5V, charger and switch section
 V('C13 R7',33.7,4.0,1.05)
 H('R6',36.9,1.55)
 H('R10 R11',35.0,6.4,0,1.1)
 V('C4',39.4,4.1)
 H('C3 C15',39.4,7.55,5.9)
 V('R2 C2',44.35,5.1,1.12)
 # Parallel MLCCs at U9, orthogonal in/out paths
 V('C16 C7 C8',48.55,2.2,0,3.35)
 H('C9',51.8,9.9)
 V('C5 C6',54.45,5.85,0,2.8)
 V('C10',55.65,7.25)
 # Local core feedback and decoupling
 V('R9',32.9,15.5)
 H('R8',34.1,14.1)
 H('C1',36.1,14.10,flip='-')
 H('C11',34.1,11.75)
 H('R54 C76',35.0,18.35,2.0)
 H('C69 C68',35.0,19.35,2.0)
 H('C67',35.65,20.35)
 H('C50 C51',39.4,19.5,5.2)
 H('C75',42,19.5)
 V('C12',43.6,16.5)
 H('C74',45.9,18.25)
 # P4 left edge, keep XTAL load pins and the DSI escape window
 H('C66',33.25,25.2)
 V('C65',33.7,27.4)
 V('C64 C63',34.6,27.4,0.9)
 V('C62',34.6,29.1)
 V('C60',35.5,29.2)
 V('C61 C59',34.6,31.1,0.9)
 H('C54 C79 R52',49,28.1,0,1.0)
 H('C89',51,28.1)
 H('C55',49,31.1)
 H('C58 C57 C56',40.6,29.35,1.85)
 V('C72 C71',34.05,28.7,1.4)
 H('R56',34.75,31.0)
 # Flash can and V33 service entrance
 V('C82 C83',14.6,4.7,1.15)
 V('R60 C84',14.6,7.35,1.15)
 H('C93 R80 C92',17.45,4,2.25)
 V('C14 R81',23.25,6.25,1)
 H('C85',24.75,8.45)
 H('C86',27.0,8.45)
 H('R76 C88',30.6,8.45,0,-4.45)
 # Sound: parallel filter pairs and gain controls
 V('C21 C20',6.95,17.7,1.15)
 H('R20 R21',13.55,17.2,0,1)
 H('C22',9.5,21.85)
 H('C23',13.55,19.3)
 s.texts=[]
def report(s):
 def ext(p):
  return [max([p[k]/2]+[abs(q[i])+q[i+2]/2 for q in p['p']])for i,k in [(1,'w'),(2,'h')]]
 for (r,d),(n,g) in itertools.combinations(s.parts.items(),2):
  if d['side']!=g['side']:continue
  dx,dy=[abs(d[c]-g[c])-h-u for c,h,u in zip('xy',ext(d),ext(g))]
  if max(dx,dy)<.19:print('tight',r,n,round(dx,3),round(dy,3))
