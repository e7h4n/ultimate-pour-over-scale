# SPDX-License-Identifier: Apache-2.0
import csv,statistics,math
from pathlib import Path
root=Path(__file__).resolve().parent.parent / 'checks'
out=csv.writer(__import__('sys').stdout,lineterminator='\n')
out.writerow('variant subset frames average p99 max update_pct wave_pct composition_pct reflection_and_drops_pct gt400 gt200'.split())
timeline=None
for variant in ['original','tiles','pie']:
    track=[]; brew=[]
    for r in list(csv.reader((root/(variant+'-60.csv')).open()))[1:]:
        i,us,s,u,a,b,c,d,e,f=map(int,r)
        track.append((i,us,s))
        if s==1: brew.append([u,max(a,b),max(c,d),max(e,f)])
    assert len(track)==6335 and len(brew)==4247 and (timeline is None or track==timeline)
    timeline=track
    slow=[r for r in brew if sum(r)>6630520]
    for name,rr in [('brew',brew),('over400',slow)]:
        if not rr: continue
        values=sorted(map(sum,rr))
        totals=list(map(sum,zip(*rr)))
        out.writerow([variant,name,len(rr),round(statistics.mean(values)),values[math.ceil(len(rr)*.99)-1],max(values),
                      *[round(v*100/sum(totals),3) for v in totals],sum(v>6630520 for v in values),sum(v>3315260 for v in values)])
    if variant!='pie':
        rows=list(csv.DictReader((root/(variant+'-lines.csv')).open()))
        assert sum(int(r['all']) for r in rows)==sum(map(sum,brew))
        assert sum(int(r['slow']) for r in rows)==sum(map(sum,slow))
