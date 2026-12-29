#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Instruction-count screening only. Not a wall clock or a cycle simulation."""
import csv,sys
from pathlib import Path
from math import ceil
names=['idle','brew','result','result+tds','off','screen_on','brew_14s_to_78s']
def p(x,pct):
    return sorted(x)[ceil(len(x)*pct/100)-1]
def summary(path,step):
    period_ns=16576300*step
    records=[list(map(int,r)) for r in list(csv.reader(Path(path).open()))[1:]]
    assert len(records)==ceil(105000000000/period_ns)
    for i,r in enumerate(records):
        assert len(r)==10 and r[0]==i and r[1]==i*period_ns//1000 and 0<=r[2]<=4 and r[3]>0
        assert (min(r[4:])>0 if r[2]!=4 else max(r[4:])==0)
    def critical(r):
        return r[3]+sum(max(r[k:k+2]) for k in (4,6,8))
    w=csv.writer(sys.stdout,lineterminator='\n')
    w.writerow(['stage','frames','critical_median','critical_p99','critical_max','peak_s',
                'perfect_balance_p99','compose_pct','median_ms_at400','p99_ms_at400','median_ms_at200','p99_ms_at200',
                'gt_period_400','gt_period_200','gt_period_100','gt_14_5ms_400','gt_14_5ms_200','gt_14_5ms_100'])
    for i,name in enumerate(names):
        rows=[r for r in records if r[2]==i or (i==5 and r[2]!=4) or (i==6 and 14000000<=r[1]<78000000)]
        cost=[critical(r) for r in rows]
        even=[r[3]+(sum(r[4:])+1)//2 for r in rows]
        compose=sum(max(r[6:8]) for r in rows)*100/sum(cost)
        w.writerow([name,len(rows),p(cost,50),p(cost,99),max(cost),max(rows,key=critical)[1]/1e6,
                p(even,99),round(compose,2)]+[round(p(cost,q)/(1000*m),3) for m in (400,200) for q in (50,99)]+
                [sum(t*1000>period_ns*m for t in cost) for m in (400,200,100)]+
                [sum(t>14500*m for t in cost) for m in (400,200,100)])
if __name__=='__main__':
    summary(sys.argv[1],int(sys.argv[2]) if len(sys.argv)>2 else 1)
