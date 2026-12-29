#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Integrate a power meter trace, no extrapolation to battery life."""
import csv,math,sys
from argparse import ArgumentParser
from bisect import bisect_right

def load(path):
    with open(path,encoding='utf-8-sig',newline='') as f:
        rows=csv.DictReader(f)
        if not {'t_s','v_V','i_mA'}<=set(rows.fieldnames or []):
            raise ValueError("CSV requires t_s,v_V,i_mA")
        t,i,p=[],[],[]
        for n,row in enumerate(rows,2):
            x,v,c=map(float,(row['t_s'],row['v_V'],row['i_mA']))
            if not all(map(math.isfinite,(x,v,c))) or v<=0 or c<0:
                raise ValueError(f"line {n}: positive supply voltage and nonnegative discharge current required")
            if t and x<=t[-1]:
                raise ValueError(f"line {n}: time must increase")
            t.append(x); i.append(c); p.append(c*v)
    if len(t)<2: raise ValueError("trace too short")
    return t,i,p

def area(t,y,a,b):
    if not t[0]<=a<b<=t[-1]: raise ValueError("trace does not cover requested window")
    total=0.0
    for j in range(bisect_right(t,a)-1,len(t)-1):
        x,z=t[j:j+2]
        if x>=b: break
        if z-x>0.0500001: raise ValueError(f"gap over 50 ms at {x}s")
        left,right=max(x,a),min(z,b)
        slope=(y[j+1]-y[j])/(z-x)
        total+=(right-left)*(y[j]+slope*((left-x)+(right-x))/2)
    return total

def measure(trace,start,rest=None):
    if rest is not None and rest<start+105: raise ValueError("REST must follow the same 105 s run")
    spans=[('replay',start,start+105),('active',start,start+100),('brew',start+14,start+78),
           ('tds',start+90,start+96),('black_stream',start+102,start+104.5)]
    if rest is not None: spans.append(('panel_stopped',rest+1,rest+7))
    t,i,p=trace
    results=[]
    for name,a,b in spans:
        q,e=area(t,i,a,b),area(t,p,a,b)
        results.append([name,round(b-a,4),round(q/(b-a),5),round(e/(b-a),5),round(q/3600,7),round(e/3600,7)])
    return results

if __name__=='__main__':
    ap=ArgumentParser(description=__doc__)
    ap.add_argument('csv')
    ap.add_argument('--start',type=float,required=True,help='first measured frame time on meter timeline, seconds')
    ap.add_argument('--rest',type=float,help='FLOAT REST time for same frequency on meter timeline, seconds')
    args=ap.parse_args()
    try: values=measure(load(args.csv),args.start,args.rest)
    except (ValueError,OSError,TypeError) as e: ap.error(str(e))
    w=csv.writer(sys.stdout,lineterminator='\n')
    w.writerow(['window','seconds','avg_mA','avg_mW','mAh','mWh'])
    w.writerows(values)
