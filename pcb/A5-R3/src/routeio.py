"""Rebuild A5 from the checked-in segment/via centre lines, in mm."""
from board import *
def readr(p):
 return [[k,int(l),*map(float,a)]for k,l,*a in (r.split()for r in Path(p).read_text().splitlines()if r.strip())]
def build(s,routes):
 assert len(s.layers)==4
 s.save();pcb(s,routes)
 table(s.dir/'Copper.csv',[['Net','LayerIndex','X','Y','X2','Y2','Width']]+s.pre+routes)
if __name__=='__main__':
 for name in ('Main','Rear'):
  build(make(name),readr(src/'routed'/(name+'.txt')))
