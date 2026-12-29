"""Reconstruct pin selections from the BOM audit, simulate both order hypotheses with either strap set."""
from pathlib import Path
import csv,os,math,subprocess
from collections import defaultdict
import numpy as np
os.chdir(Path(__file__).resolve().parent)
def read(n):return list(csv.DictReader(open(n,encoding='utf-8-sig')))
def emit(n,h,data):
 with open(n+'.csv','w',encoding='utf-8-sig') as f:
  w=csv.writer(f);w.writerow(h.split());w.writerows(data)
# Series resistance estimate includes all branches on the raw net. Excludes shared power planes.
R={}
C={r['Net']:float(r['sum_mOhm20_no_planes'])/1000 for r in read('../Checks/copper-nets.csv')}
for q in read('../Assembly/Options.csv'):
 R[q['fit after test']]=C['X'+q['channel']+'_'+q['Main socket'][-1]]+C.get(q['net'],0)*(q['function'][0]=='S')
for d in ['raw','decks']:Path(d).mkdir(exist_ok=True)
length={r['ID']:float(r['guide mm']) for r in read('../Assembly/wire_length.csv')}
opts=read('../Assembly/Options.csv')
def maps(i,a):return {int(r['Main socket'][-1]):(r['function'],r['fit after test'])for r in opts if r['channel']==str(i) and r['hypothesis']==a}
def exc(i,a):
 return sum(R[k] for role,k in maps(i,a).values()if role in ('E+','E-'))
def resist(i,a,awg=38,extra=0,contact=.030):
 # OEM lead gauge and hidden anchor length not known.
 h=f'H0{2+i}';wire={38:2.165,34:.856,32:.538}[awg]*(length[h]+extra)/1000
 return wire,exc(i,a),2*wire+exc(i,a),2*(contact+.020)
def main():
 results=[];ranges=[]
 for i in (1,2):
  for actual in ('A','B'):
   oem={role:n for n,(role,_) in maps(i,actual).items()}
   ep,em,sp,sn=[oem[s] for s in ['E+','E-','S+','S-']]
   for sel in ('A','B'):
    for arm in (350,1000):
     rw,rc,rpair,rf=resist(i,sel)
     # DC/low-frequency resistor model. No hardware stimulus. Strain = 0 .. 2 mV/V.
     name=f'map_{i}_{arm}_{actual}_{sel}'
     src=f"""Float35 A4 hypothetical OEM {actual} selected {sel}  arm {arm}
VEX vcc 0 3.3
Vstrain strain 0 PWL(0 0 1m 0 1.1m 1 3m 1)
RtopL raw{ep} raw{sp} R={{{arm}*(1-.002*v(strain))}}
RbotL raw{sp} raw{em} R={{{arm}*(1+.002*v(strain))}}
RtopR raw{ep} raw{sn} R={{{arm}*(1+.002*v(strain))}}
RbotR raw{sn} raw{em} R={{{arm}*(1-.002*v(strain))}}
"""
     for n,(func,r) in maps(i,sel).items():
      dest={'E+':'vcc','E-':'0','S+':'vp','S-':'vn'}[func]
      src+=f"Rwire{n} raw{n} x{n} {rw}\nRcontact{n} x{n} y{n} .03\n{r} y{n} z{n} .02\nRtrack{n} z{n} {dest} {R[r]}\n"
     src+="""
Rp vp a 100.1
Rn vn b 99.9
Ci a b 100n
Ca a 0 1.05n
Cb b 0 .95n
Rin a b 100meg
.options reltol=1e-7 abstol=1e-11
.control
set wr_vecnames
set wr_singlescale
tran 2u 3m
wrdata raw/"""+name+""".txt v(a) v(b) i(VEX)
quit
.endc
.end
"""
     path=Path('decks')/(name+'.cir');path.write_text(src)
     log=Path(f'raw/{name}.log')
     with log.open('w') as f:subprocess.run(['ngspice','-b',str(path)],stdout=f,stderr=subprocess.STDOUT,check=True)
     assert not any(k in log.read_text()for k in ('Error','aborted','singular matrix'))
     time,p,n,c=np.loadtxt(f'raw/{name}.txt',skiprows=1).T
     d=(p-n)*1000
     assert time[-1]>.00299 and np.isfinite(d).all()
     over=max(abs(d))>12.890625
     results.append([i,arm,actual,sel,round(d[0],6),round(d[-1],6),round(-1000*c[-1],6),round(min(p.min(),n.min()),6),round(max(p.max(),n.max()),6),'OVER' if over else 'IN RANGE'])
     assert (actual!=sel)==over
     if actual==sel:assert abs(d[0])<.002 and 6.55<d[-1]<6.61
   for awg in [32,34,38]:
    for hidden in [0,30]:
     for contact in [.015,.030,.08]:
      w,q,cu,other=resist(i,actual,awg,hidden,contact)
      for arm in [350,1000]:
       for dt in [0,20,40]:
        new=cu*(1+.00393*dt)+other
        ranges.append([i,actual,arm,awg,hidden,contact,dt,round(q,7),round(cu+other,7),round(3.3*new*1000/(arm+new),5),round(3000*((arm+cu+other)/(arm+new)-1),6),round(3000*((arm+new)/(arm+new+.02)-1),6)])
 emit('pin-tests','ch arm_Ohm assumed_OEM fitted zero_mV full_mV full_mA min_input_V max_input_V PGA128',results)
 emit('wire-budget','ch fitted bridge_Ohm AWG hidden_mm contact_each_Ohm delta_C pcb_pair_Ohm loop_room_Ohm drop_mV temp_error_g_3kg contact_plus20mOhm_g_3kg',ranges)
 print('bridge transient cases',len(results),'loop cases',len(ranges))
if __name__=='__main__':main()
