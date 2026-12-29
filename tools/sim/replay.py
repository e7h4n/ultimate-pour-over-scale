"""Replay coffee exports. No network, no device. Pass data/csv and optionally a prior comparison CSV."""
import csv,sys,tempfile,subprocess
from decimal import Decimal
from pathlib import Path
root=Path(__file__).resolve().parents[2]
def units(s,k):
    x=Decimal(s)*k
    assert x==int(x)
    return int(x)
old={}
if len(sys.argv)>2:
    with open(sys.argv[2]) as f:
        old={r['slug']:r for r in csv.DictReader(f) if r['input']=='total_and_server'}
count=samples=starts=ends=matched=longs=longstarts=longearly=0
with tempfile.TemporaryDirectory() as tmp:
    exe=Path(tmp)/'replay'
    subprocess.run(['gcc','-Wall','-Wextra','-Werror','-O2','-Imain','-Imain/cw','-Icommon',
                    'tools/sim/replay.c','main/scale.c','main/flow.c','main/cw/duo.c','main/cw/pour.c',
                    '-lm','-o',exe],cwd=root,check=True)
    print('trace,elapsed_s,confirmed_s,onset_s,end_event_s,points,water_g,out_g')
    for p in sorted(Path(sys.argv[1]).glob('*.csv')):
        with p.open() as f:
            data=csv.DictReader(f)
            if 'out_g' not in data.fieldnames: continue
            a=[(units(r['t_s'],10),units(r['weight_g'],100),units(r['out_g'],100)) for r in data]
        assert a and all(y[0]==x[0]+1 for x,y in zip(a,a[1:]))
        result=subprocess.run([exe],input=''.join('%d %d %d\n'%x for x in a),capture_output=True,text=True,check=True)
        start,onset,end,n,w,b=map(int,result.stdout.split())
        last=a[-1][0]
        print(p.stem,last/10,*[v/10 if v>=0 else '' for v in (start,onset,end)],n,w/100,b/100,sep=',')
        count+=1
        samples+=len(a)
        starts+=start>=0
        ends+=end>=0
        if len(a)>=300:
            longs+=1
            longstarts+=start>=0
            longearly+=0<=end<last
        if old:
            prior=old[p.stem]
            events=tuple(units(prior[k],10) if prior[k] else -1 for k in ('confirm_s','onset_s','tds_entry_s'))
            if events==(start,onset,end): matched+=1
            else: print('diff',p.stem,events,(start,onset,end),file=sys.stderr)
assert count>0
print('traces',count,'samples',samples,'starts',starts,'ends',ends,'>=300 points',longs,'starts',longstarts,'early ends',longearly,file=sys.stderr)
if old:
    print('matched all three event timestamps including absent events',matched,'/',count,file=sys.stderr)
    assert matched==count==len(old)
