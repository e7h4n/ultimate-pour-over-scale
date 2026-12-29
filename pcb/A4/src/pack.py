import math
def placer(s):
 occ={'F':[],'B':[]}
 def add(d):
  x,y=d['x'],d['y']
  w=max([d['w']/2]+[abs(i[1])+i[3]/2 for i in d['p']])
  h=max([d['h']/2]+[abs(i[2])+i[4]/2 for i in d['p']])
  l=occ[d['side']]
  for X,Y,W,H in l:
   if abs(X-x)<W+w+.12 and abs(Y-y)<H+h+.12:print('tight',d['val'],x,y,'to',X,Y)
  l.append((x,y,w,h))
 for d in s.parts.values():add(d)
 for L,l in occ.items():
  l.extend([(60.6,24.85,1.84,3.67),(25.9,2.5,2.25,2.25),(84.3,2.5,2.25,2.25),(86,29,2.2,3.7),(40,33.1,50,.65),(53.5,25.75,6.17,1.85)])
  if L=='B':l.extend([(42,25.85,5.8,5.75),(37.65,16.8,1.22,.8),(23.8,29.2,7.9,3.3),(2,17.5,1.45,4.3),(14,23,1,1.25)])
  else:l.extend([(42,31.4,5.7,1.5),(46,25,11.5,3.8),(37.1,27,1.1,4),(58,22.35,.8,.6),(44,2.2,44,2.6)])
 opts=sorted((i*i+j*j,i,j) for i in range(-44,45) for j in range(-44,45))
 def place(r,v,x,y,n,m='GND',size='0402',side='B'):
  W,H={'0402':(.76,.29),'0603':(1.165,.46),'0805':(1.485,.675)}[size];l=occ[side]
  for d,i,j in opts:
   X=round(x+i*.25,3);Y=round(y+j*.25,3)
   for a,w,h in [(0,W,H),(1,H,W)]:
    if X-w<.6 or Y-h<.5 or X+w>86.5 or Y+h>32:continue
    if any(abs(X-u)<w+U+.245 and abs(Y-t)<h+T+.245 for u,t,U,T in l):continue
    if d>256:print('far',r,n,round(d**.5/4,1))
    s.rc(r,v,X,Y,n,m,a,size,side);l.append((X,Y,w,h));return
  raise Exception(r)
 return place
