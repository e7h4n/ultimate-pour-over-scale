"""Interpret intersections and verify invariants, fail on unclassified overlaps."""
from common import *
from collections import Counter
def tag(a,b):
 pair={a,b}
 if pair=={'M_TF_loaded','M_J8'}:return 'TF 卡与卡座外包络，未建内部空腔'
 if pair=={'Loop1','Sleeve1'}:return '同一束线的外套管包络，STEP 已分段'
 if pair=={'G_cover','NFC_REF_PSA'}:return '玻璃与天线背胶名义共面，检查 GLB 舍入'
 if pair=={'E_foam','Deck'}:return '电池泡棉与中框名义接触，检查压缩量'
 if (a.startswith('R_pinSW') and b=='R_SW1'):return '开关引脚在开关体内'
 if pair in [{'Loop1','Plug1'},{'Loop2','Plug2'}]:return '原线进入自己的插头包络'
 if pair in [{'H05.1','H05'},{'N_Probe','H05'}]:return '温度探头或分岔处接触'
 for k,j in [(a,b),(b,a)]:
  for lead,mates in [('H01.',['R_J2','M_J2']),('H02.',['M_J3','E_terminal']),('H05.',['M_J6']),('H06.',['M_J7'])]:
   if k.startswith(lead) and j in mates:return '引线端与焊接或端子区域'
 raise ValueError(pair)
data=[[a,b,v,tag(a,b)] for a,b,v in rows('Overlap.csv') if float(v)>.0001]
for a,b,v,reason in data:assert 'Ring' not in (a,b) and not any('Screw' in z for z in (a,b))
write('Contacts.csv','a,b,mm3,interpretation',data)
print(Counter(r[-1] for r in data))
for n,name in [(490,'Install'),(181,'DeckDrop'),(18,'ScrewSweep')]:
 result=rows(name+'.csv');assert len(result)==n and all(r[-1]=='[]' for r in result)
assert len(rows('Lay-in.csv'))==286
assert len(rows('Mounts.csv'))==10
assert len(rows('GLB.csv'))==4
assert len(rows('PlugSweep.csv'))==4 and sum(float(r[7])>0.0001 for r in rows('PlugSweep.csv'))==1
for key in ['Float35','Float35-Core']:
 a=rows(key+'.csv');check_screws([r[0] for r in a])
 back=rows(key+'-Readback.csv')
 assert len(a)==len(back) and all(r[2]=='True' for r in back)
print('checks complete')
