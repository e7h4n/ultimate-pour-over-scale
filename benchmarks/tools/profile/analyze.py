import subprocess,sys,csv,os,re
from collections import Counter
from pathlib import Path
label,image,counts=sys.argv[1:4]
data=list(csv.reader(open(label+'.pc')))
assert len(data)>2000
lines=subprocess.check_output(['riscv32-esp-elf-addr2line','-e',image,'-f'],input=''.join(pc+'\n' for pc,_,_ in data),text=True).splitlines()
assert len(lines)==2*len(data)
cost=Counter()
for j,(pc,a,b) in enumerate(data):
    func=lines[2*j]; line=lines[2*j+1].split(' ')[0].split('/')[-1]
    cost[func,line,'all']+=int(a)
    cost[func,line,'slow']+=int(b)
agg=Counter(); detail=Counter()
with open(label+'-lines.csv','w') as fw:
    w=csv.writer(fw)
    w.writerow(['function','fileline','all','slow'])
    for func,line,k in sorted(cost):
        if k!='all': continue
        w.writerow([func,line,cost[func,line,'all'],cost[func,line,'slow']])
        for k in ['all','slow']:
            agg[k,func]+=cost[func,line,k]
            detail[k,line]+=cost[func,line,k]
total=Counter()
n=Counter()
for row in list(csv.reader(open(counts)))[1:]:
    f,t,s,u,i,j,l,m,p,q=map(int,row)
    if s!=1: continue
    x=u+max(i,j)+max(l,m)+max(p,q)
    total['all']+=x; n['all']+=1
    if x>6630520: total['slow']+=x;n['slow']+=1
for k in ['all','slow']:
    assert total[k]==sum(c for (key,func),c in agg.items() if key==k)
    print(k,n[k],total[k])
    for m in (agg,detail):
        print('  '.join([f"{func} {100*c/total[k]:.2f}" for (key,func),c in m.most_common() if k==key and c/total[k]>.008][:24]))
