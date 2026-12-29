"""Compensate change in C6 SDIO path lengths. Dimensioned, chamfered detours, in local mm."""
import shapely as sh
import numpy as np
import math
def tune(s,rows):
 goal={'RAD_SCK':7.0,'RAD_CMD':6.9,'RAD1':4.0,'RAD3':2.32}
 # Route obstacles include vias on every layer, pad bounds and existing copper.
 for net,extra in goal.items():
  obs=[[] for _ in range(4)]
  for k,l,x,y,u,v,w in s.pre+rows:
   if k==net:continue
   for j in (range(4) if l<0 else [l]):
    obs[j].append((sh.Point(x,y) if l<0 else sh.LineString([(x,y),(u,v)])).buffer(w/2+.163,quad_segs=9))
  for p in s.parts.values():
   for i,xx,yy,w,h,d in p['p']:
    x=p['x']+xx;y=p['y']+yy
    for j in (range(4) if d else [int(p['side']=='B')]):
     obs[j].append(sh.box(x-w/2-.164,y-h/2-.164,x+w/2+.164,y+h/2+.164))
  tree=[sh.STRtree(a) for a in obs]
  def path(t,w,d,c):
   return np.array([[t,0],[t+c,c],[t+c,d-c],[t+2*c,d],[t+w-2*c,d],[t+w-c,d-c],[t+w-c,c],[t+w,0]])
  avoid={};total=0.
  while extra-total>.09:
   best=None
   for ix,(k,l,x,y,u,v,w) in enumerate(rows):
    if k!=net or l<0:continue
    L=math.hypot(u-x,v-y)
    if L<1.48 or ix in avoid:continue
    X=np.array([x,y]);a=np.array([u-x,v-y])/L
    own=[]
    for j,(kk,ll,xx,yy,uu,vv,ww) in enumerate(rows):
     if kk==net and ix!=j and ll in (l,-1):
      own.append((sh.Point(xx,yy) if ll<0 else sh.LineString([(xx,yy),(uu,vv)])).buffer(.39 if ll>=0 else .48))
    mt=sh.STRtree(own)
    for side in [1,-1]:
     b=side*np.array([-a[1],a[0]])
     for width in [1.7,1.28,1.04]:
      c=.18 if width>1.1 else .145
      for pos in np.arange(.19,L-width-.18,.16):
       last=0
       for depth in np.arange(2*c,2.051,.1):
        f=path(pos,width,depth,c)
        q=X+f[:,:1]*a+f[:,1:]*b
        seg=sh.LineString(q)
        if len(tree[l].query(seg,predicate='intersects')) or len(mt.query(seg,predicate='intersects')):break
        gain=depth*2-(8-4*math.sqrt(2))*c
        if gain>extra-total+.15:break
        score=gain+.16*width-.14*(l==1)-.08*abs(.5*L-pos-width/2)/L
        if best is None or score>best[0]:best=(score,ix,gain,q)
   if best is None:break
   _,ix,gain,q=best;total+=gain
   k,l,x,y,u,v,w=rows[ix];pts=np.round(np.vstack(([x,y],q,[u,v])),4)
   avoid={i+(len(pts)-2 if i>ix else 0):True for i in avoid};avoid.update({i:True for i in range(ix+1,ix+len(pts)-2)})
   rows[ix:ix+1]=[[k,l,*a,*b,w] for a,b in zip(pts,pts[1:]) if math.dist(a,b)>.001]
  print(net,'planned correction',extra,'actual',round(total,3),flush=True)
 return rows
