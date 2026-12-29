from eda import *
import subprocess,sys
def run(name,exe):
 s=Board(name);j=json.load(open(s.dir/'layout.json'));del j['dir'];s.__dict__.update(j)
 n=s.nets;F=open(s.dir/'route.in','w')
 def out(*a):print(*a,file=F)
 out(s.W,s.H,len(s.layers),len(n))
 for k,i in n.items():out(i,k,4 if k=='AV3' else 3 if k=='SYS' else 2 if k=='HP' else int(k in s.plane))
 skip=set('D0_P D0_N CK_P CK_N'.split())
 from lock import keep
 frozen=keep(s);skip.update(frozen)
 for e in s.edges:
  if len(e)==2:pts=e
  else:
   import numpy as np
   A,B,C=np.array(e);m=np.linalg.solve(np.array([B-A,C-A]),np.array([B@B-A@A,C@C-A@A])/2)
   a,b,c=[math.atan2(y,x) for x,y in [A-m,B-m,C-m]]
   pts=[m+np.linalg.norm(A-m)*np.array([math.cos(u),math.sin(u)]) for u in np.linspace(a,a+2*((b-a+math.pi)%(math.pi*2)-math.pi),25)]
  for a,b in zip(pts,pts[1:]):out('s',-1,-2,*a,*b,0)
 for d,z in s.parts.items():
  for i,x,y,w,h,dr in z['p']:
   nn=z['ns'].get(i,'-')
   if dr and not i:w+=.15;h+=.15
   out('p',n[nn] if nn!='-' else -3,-1 if dr else int(z['side']=='B'),x+z['x'],y+z['y'],w,h,'frozen' if nn in frozen else d+'.'+i)
 if not s.main:
  for x,y in [(11,8.7),(22.5,14)]:out('p',-3,1,x,y,4.06,4.06,'lock')
 for k,*t in s.pre:
  if k in skip-frozen and t[0]!=-1:t[-1]=.16 # guard corridor for DSI, actual track .108
  out('s',n[k],*t)
 # extra capped thermal/return vias
 for x,y in ([(42+i,25.85+j) for i in [-2.85,-.95,.95,2.85] for j in [-2.85,-.95,.95,2.85]]+[(51.8,5.45),(51.8,7.35),(42,5.1),(69.1,24.3)] if s.main else []):
  s.via('GND',x,y);out('s',n['GND'],*s.pre[-1][1:])
 def cost(k):
  if k in 'LX_HP LX1 LX2 SWP SWN XP XN CP1 CN1 CP2 CN2'.split():return (1,.42 if k.startswith('LX') else .24 if k.startswith('SW') else .145)
  if k in ['GND','V33','HP']:return (4 if k=='GND' else 3,.34 if k=='GND' else .39)
  if k=='SYS':return (2,.38)
  if k in 'BAT CELL VBUS BUS'.split():return (2,.62 if k in ['BAT','CELL','SYS'] else .45)
  if k in 'P1 P2 N1 N2 INP1 INP2 INN1 INN2 FB_HP'.split():return (5,.145)
  if k.startswith('F') or k in ['PHY','PSRAM','AV3','INV','BOOST']:return (6,.25 if k in ['FLASH','PSRAM','INV','BOOST','AV3'] else .13)
  if k in ['SWIRE','ARM','T_EX','P4_TX','TP_RST','TP_INT','N_RST','N_SCL','N_SDA','RST_IN','PU']:return (6.5,.105)
  if k.startswith(('TF','RAD')):return (7,.108)
  if k in ['SD3','OUTP','OUTN','SPK_P','SPK_N','ELVDD','ELVSS','VIO','VCI']:return (8,.19)
  return (9,.105)
 order=[k for k in n if k not in skip and k!='-' and not k.startswith('unconnected-')]
 order.sort(key=lambda k:cost(k)[0])
 if name=='Main':
  prefer=(src/'netorder.txt').read_text().split()
  order.sort(key=lambda k:prefer.index(k) if k in prefer else 500)
 for k in order:out('n',n[k],cost(k)[1])
 F.close()
 if exe:
  with open(s.dir/'route.in') as inf,open(s.dir/'route.txt','w') as fo:subprocess.run([exe],stdin=inf,stdout=fo,check=True)
 rows=[]
 for l in open(s.dir/'route.txt'):
  k,L,*a=l.split();rows.append([k,int(L),*map(float,a)])
 # Delete single-layer fanout vias after joining the net tree
 ends=defaultdict(set)
 for k,L,x,y,u,v,w in rows:
  if L>=0:
   ends[k,x,y].add(L);ends[k,u,v].add(L)
 for k,L,x,y,u,v,w in rows:
  if L!=-1 or k in s.plane:continue
  for d in s.parts.values():
   for i,X,Y,W,H,_ in d['p']:
    if d['ns'].get(i)==k and abs(X+d['x']-x)<=W/2+.05 and abs(Y+d['y']-y)<=H/2+.05:ends[k,x,y].add(int(d['side']=='B'))
  for n1,l1,a,b,c,d,width in rows:
   if n1==k and l1>=0 and min(a,c)<=x<=max(a,c) and min(b,d)<=y<=max(b,d) and abs((x-a)*(d-b)-(y-b)*(c-a))<.00001:ends[k,x,y].add(l1)
 rows=[v for v in rows if v[1]!=-1 or v[0] in s.plane or len(ends[v[0],v[2],v[3]])>1]
 if s.main:
  from tune import tune
  rows=tune(s,rows)
 table(s.dir/'Copper.csv',[['Net','LayerIndex','X','Y','X2','Y2','Width']]+s.pre+rows)
 pcb(s,rows)
if __name__=='__main__':
 for b in sys.argv[2:] or ['Rear','Main']:run(b,None if sys.argv[1]=='read' else sys.argv[1])
