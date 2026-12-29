from eda import *
import networkx as nx
from shapely.geometry import LineString,Point,box
from shapely.ops import nearest_points
import itertools
def load(n):
 j=json.load(open(base/n/'layout.json'))
 D=defaultdict(list);P=defaultdict(dict)
 for r,p in j['parts'].items():
  for i,x,y,w,h,dr in p['p']:
   k=p['ns'].get(i,'-')
   if k=='-':continue
   P[k][r+'.'+i]=(round(p['x']+x,5),round(p['y']+y,5),int(p['side']=='B'),w,h)
 for k,l,*a in list(csv.reader(open(base/n/'Copper.csv')))[1:]:
  x,y,u,v,w=map(float,a)
  D[k].append((int(l),LineString([(x,y),(u,v)]) if int(l)>=0 else Point(x,y),w))
 return D,P
def ref(p,r):
 return next(q for q in p if q.startswith(r+'.'))
def walk(k,r,s):
 a,b=ref(P[k],r),ref(P[k],s)
 G=nx.Graph()
 traces=[(l,g,w) for l,g,w in D[k] if l>=0]
 items=[(g.x,g.y,-1,w,w) for l,g,w in D[k] if l==-1]+list(P[k].values())
 for l,g,w in traces:
  items.extend((x,y,l,0.,0.) for x,y in g.coords)
 def node(item,l):
  x,y,_,*_=item;return round(x,5),round(y,5),l
 def join(a,b,vertical=False):
  length=math.dist(a[:2],b[:2])
  if vertical: length=abs([.0175,1.5825,.232,1.368][a[2]]-[.0175,1.5825,.232,1.368][b[2]])
  if a!=b:G.add_edge(a,b,d=length,v=int(vertical),cost=length+.000001*int(vertical))
 for l,g,w in traces:
  vals=[]
  for e in items:
   x,y,side,u,v=e
   if side not in (l,-1):continue
   if u>0:
    if g.distance(box(x-u/2,y-v/2,x+u/2,y+v/2))>=w/2-.00001:continue
   elif g.distance(Point(x,y))>1e-5:continue
   d=g.project(Point(x,y));q=g.interpolate(d);n=node((q.x,q.y,l),l);vals.append((d,n))
   join(node(e,l),n)
  vals=sorted(set(vals))
  for (_,i),(_,j) in zip(vals,vals[1:]):join(i,j)
 for e in items:
  if e[2]!=-1:continue
  for l in range(4):
   for j in range(l):join(node(e,l),node(e,j),True)
 for i,e in enumerate(items):
  if not e[3]:continue
  for f in items[i+1:]:
   if not f[3] or (e[2]!=-1 and f[2]!=-1 and e[2]!=f[2]):continue
   if abs(e[0]-f[0])<=(e[3]+f[3])/2 and abs(e[1]-f[1])<=(e[4]+f[4])/2:
    layer=max(0,e[2],f[2]);join(node(e,layer),node(f,layer))
 path=nx.shortest_path(G,P[k][a][:3],P[k][b][:3],weight='cost')
 edges=[G[u][v] for u,v in zip(path,path[1:])]
 return [sum(e['d'] for e in edges if not e['v']),sum(e['d'] for e in edges if e['v']),sum(e['v'] for e in edges)]
D,P=load('Main')
rows=[];bus=[];gds=[g for l,g,w in D['GND'] if l<0]
for k in sorted(D):
 Ls=D[k];length=sum(g.length for l,g,w in Ls)
 r20=sum(g.length*.01724/(w*(35 if l in (0,1) else 18)) if l!=-1 else .01724*1.6/(math.pi*(.18 if w<.4 else .2)*20) for l,g,w in Ls)
 rows.append([k,round(length,4),sum(l<0 for l,g,w in Ls),min([w for l,g,w in Ls if l>=0] or [0]),round(1000*r20,3)])
table(base/'Checks'/'copper-nets.csv',[['Net','all_branches_planar_mm','via_count','min_width','sum_mOhm20_no_planes']]+rows)
for prefix,dst,ser in [('TF','J8','R63'),('RAD','U3','R64'),('F','U2','R53')]:
 clk='FCK' if prefix=='F' else prefix+'_CLK';end='FCLK' if prefix=='F' else prefix+'_SCK'
 value=[u+v for u,v in zip(walk(clk,'U1',ser),walk(end,ser,dst))]
 R=P[clk][ref(P[clk],ser)];T=P[end][ref(P[end],ser)]
 value[0]+=math.dist(R[:2],T[:2])
 c=sum(value[:2])
 signals=['FD','FQ','FWP','FHOLD','FCS'] if prefix=='F' else [prefix+v for v in ['_CMD','0','1','2','3']]
 for sig in [clk,*signals]:
  a,b,v=value if sig==clk else walk(sig,'U1',dst)
  bus.append([dst,sig,round(a,4),round(b,4),v,round(a+b,4),round(a+b-c,4),'review' if prefix=='F' else 'outside' if abs(a+b-c)>1.27 else 'length_only_ok'])
table(base/'Checks'/'bus.csv',[['target','line','planar_mm_inc_series','est_vertical_mm','transitions','path_mm','delta_clk_mm','disposition']]+bus)
pairs=['CK_N','CK_P','D0_N','D0_P']
high=['TF_CLK','TF_SCK','RAD_CLK','RAD_SCK','FCK','FCLK','LX1','LX2','LX_HP','SWP','SWN','I2S_CK','I2S_D','A1_CK','A2_CK']
def mindist(n,others,outer=True):
 return min((g.distance(t)-(w+W)/2,k,l) for k in others for l,g,w in D[n] for L,t,W in D[k] if L==l and (not outer or l>=0))
rows=[]
for k in pairs:
 v=next(g for l,g,w in D[k] if l<0)
 near=sorted(v.distance(q) for q in gds)
 refnet=pairs[2:] if k in pairs[:2] else pairs[:2]
 rows.append([k,*walk(k,'U1','J1'),*near[:2],*mindist(k,refnet),*mindist(k,high)])
table(base/'Checks'/'dsi.csv',[['Net','planar_mm','via_mm','changes','GND1','GND2','pair_gap','other','layer','clock_gap','aggressor','layer']]+rows)
rows=[]
for k in ['P1','N1','P2','N2','INP1','INN1','INP2','INN2','REFP1','REFN1','REFP2','REFN2','FB_HP','XP','XN']:
 rows.append([k,*mindist(k,high,False),*mindist(k,high)])
table(base/'Checks'/'aggressors.csv',[['Net','gap_inc_via','other','layer','traces_only','other','layer']]+rows)
