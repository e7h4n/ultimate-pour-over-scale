"""Extra DFM screen: rectangular pad openings, 1:1 mask openings.
No registration tolerance, teardrops or solder flow modeled. Not a fab ruling.
"""
from pathlib import Path
import csv,json,math
from vias import drill
for b in ('Main','Rear'):
 parts=json.load(open(b+'/layout.json'))['parts']
 pads=[(n,i,d['side'],d['x']+x,d['y']+y,w/2,h/2) for n,d in parts.items()for i,x,y,w,h,r in d['p']if i and not r]
 lines=[['via net','u','v','bore mm','nearest ref','pad','side','nominal bore to mask opening mm']]
 for v in csv.DictReader(open(b+'/Copper.csv',encoding='utf-8-sig')):
  if v['LayerIndex']!='-1':continue
  a,c=float(v['X']),float(v['Y']);dia=drill(b,float(v['Width']))
  dist,n,i,side=min((math.hypot(max(abs(x-a)-w,0),max(abs(y-c)-h,0))-dia/2,n,i,side) for n,i,side,x,y,w,h in pads)
  lines.append([v['Net'],a,c,dia,n,i,side,round(dist,4)])
 with open('Checks/'+b+'-mask.csv','w',encoding='utf-8-sig')as f:
  csv.writer(f).writerows([lines[0]]+sorted(lines[1:],key=lambda r:r[-1]))
 print(b,len(lines)-1,'via drills;',sum(v[-1]<=0 for v in lines[1:]),'touching bounding boxes of SMD mask openings;',sum(0<v[-1]<.100 for v in lines[1:]),'more within 0.100 mm')
 assert all(v[-1] >= .100 for v in lines[1:]), b+' via drill too near a mask opening'
