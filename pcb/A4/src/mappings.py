from eda import *
def read(p):return list(csv.DictReader(open(base/p,encoding='utf-8-sig')))
a=read('Main/Pins.csv')
old=json.load(open(src/'m34/A2-Main.json'))['parts']
for ref in ['U1','U3','U13','U14']:
 q={x['Pad']:x['Net'] for x in a if x['Ref']==ref}
 assert q==old[ref]['ns'],(ref,[(n,x,old[ref]['ns'].get(n)) for n,x in q.items() if old[ref]['ns'].get(n)!=x])
gpio=read('Firmware/P4-GPIO.csv')
for item in gpio:
 assert any(p['Ref']=='U1' and p['Pad']==item['U1 pad'] and p['Net']==item['Net'] for p in a),item
table(base/'Firmware/C6-Pins.csv',[list(a[0])]+[list(x.values()) for x in a if x['Ref']=='U3'])
table(base/'Firmware/Probe.csv',[['Point','Signal','X_mm','Y_mm','side','Z_mm']]+[[p['Ref'],p['Net'],round(float(p['local X'])-37.4,4),round(-105.3-float(p['local Y']),4),p['Face'],15.75 if p['Face']=='B' else 17.35]for p in a if p['Ref'].startswith('TP')])
