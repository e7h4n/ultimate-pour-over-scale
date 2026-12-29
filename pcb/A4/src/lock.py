"""Reserve the reference A1 high speed artwork before all power and low-speed routing."""
from eda import *
def keep(s):
 if not s.main:return set()
 old=json.load(open(src/'reference/Main.json'))['parts']
 frozen=set('TF_CLK TF_SCK TF0 TF1 TF2 TF3 TF_CMD RAD_CLK FD FQ FCS FWP FHOLD FCK FCLK XN XP'.split())
 for ref,d in s.parts.items():
  if not frozen.intersection(d['ns'].values()):continue
  q=old[ref]
  assert (d['x'],d['y'],d['p'])==(q['x'],q['y'],q['p']),ref
 for k,l,*a in list(csv.reader(open(src/'reference/Main.csv')))[1:]:
  if k in frozen:s.pre.append([k,int(l),*map(float,a)])
 for x,y in [(48.,21.),(49.,21.),(49.60,26.78),(50.80,26.93),(51.70,25.625)]:s.pre.append(['GND',-1,x,y,x,y,.38])
 # Kelvin control link from U1.78 reaches U10.5 directly on F.
 k='FB_HP';frozen.add(k)
 s.link(k,1,.105,(37.65,30.75),(37.75,30.15))
 for x,y in [(37.75,30.15),(33.70,16.55)]:s.pre.append([k,-1,x,y,x,y,.38])
 s.link(k,0,.145,(33.7,16.55),(37.25,20.1),(37.25,20.85),(36.9,21.2),(36.9,29.3),(37.75,30.15))
 s.link(k,1,.145,(32.9,16),(33.15,16),(33.7,16.55))
 s.link(k,1,.145,(34.2,15.25),(33.35,16.1),(33.25,16.1))
 s.link(k,1,.145,(35.6,14.1),(34.6,14.1),(34.6,14.85),(34.2,15.25))
 return frozen
