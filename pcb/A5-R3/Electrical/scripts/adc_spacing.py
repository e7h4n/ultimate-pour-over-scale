"""Layer-by-layer minimum copper separation for ADC inputs, after geometry.py.

The analog side includes P/N ahead of the filter and INP/INN after it.
The checks concern physical copper separation, not voltage or noise margins.
"""
import csv
import json
from pathlib import Path
import shapely as sh

groups = {
    'ADC control': 'A1_CK A1_RDY A2_CK A2_RDY A_PD'.split(),
    'USB': 'USB_DP USB_DM DBG_DP DBG_DM'.split(),
    'SDIO': [p+s for p in ('RAD','TF') for s in ('_CMD','_SCK','_CLK','0','1','2','3')],
    'switch nodes': 'LX1 LX2 LX_A1 LX_A2 LX_HP LX_N SWN SWP'.split()
}

def copper(board, names, layer):
    items = [(label,sh.from_wkb(s)) for n,l,_,label,s,_ in board['pads'] if n in names and l==layer]
    items += [(n+'/via',sh.Point(p).buffer(w/2,quad_segs=64)) for n,p,w,_ in board['vias'] if n in names]
    items += [(n+'/trace',sh.LineString([p,q]).buffer(w/2,quad_segs=64)) for n,l,p,q,w in board['tracks'] if n in names and l==layer]
    items += [(n+'/zone',sh.from_wkb(s)) for n,l,s in board['zones'] if n in names and l==layer]
    return [(ref,poly) for ref,poly in items if not poly.is_empty]

def audit(board):
    out = []
    for ch in ('1','2'):
        analog = [n+ch for n in ('P','N','INP','INN')]
        for label,names in groups.items():
            best = []
            for layer,side in enumerate(('F','In1','In2','B')):
                a = copper(board,analog,layer)
                d = copper(board,names,layer)
                if not a or not d:
                    continue
                dist = sh.distance([g for _,g in a],[[g] for _,g in d])
                k = int(dist.argmin())
                j,i = divmod(k,len(a))
                best.append((round(float(dist[j,i]),5),side,a[i][0],d[j][0]))
            out.append([ch,label,*min(best)])
    return out

if __name__ == '__main__':
    results = audit(json.loads(Path('raw/Main.json').read_text()))
    with Path('data/adc_spacing.csv').open('w',encoding='utf-8-sig',newline='') as f:
        csv.writer(f).writerows([['channel','group','min same-layer gap mm','layer','analog','other'],*results])
    print(*results,sep='\n')
