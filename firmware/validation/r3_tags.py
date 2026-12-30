"""NDEF Text fixtures. Write as complete messages using an NDEF-aware app."""
from pathlib import Path
import csv, hashlib, sys, struct, zlib
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scale/main'))
from pack_flavor import catalog
root=Path(__file__).resolve().parents[2]/'assets/flavor'
dest=Path(sys.argv[1])
catalog(root, dest)
out=dest/'tags'
out.mkdir(exist_ok=True)
rows=list(csv.DictReader((root/'catalog.csv').open(encoding='utf-8-sig')))
blob=(dest/'float_flavor.bin').read_bytes()
index=(dest/'flavor_index.h').read_text().split('{')[1].split('}')[0]
offsets=list(map(int,index.split(',')))
assert len(offsets)==74 and offsets[0]==0 and offsets[-1]==len(blob)
with (out/'index.csv').open('w',encoding='utf-8-sig',newline='') as dst:
    w=csv.writer(dst)
    w.writerow(['NDEF Text (en)','name','asset','NDEF file','BGRA width','height','P4FA SHA256'])
    for i,r in enumerate(rows,1):
        flavor=r['资产ID']
        text=f'F35:{i:02d}'
        record=b'\xd1\x01\x09T\x02en'+text.encode('ascii')
        assert len(record)==13
        name=f'F35-{i:02d}.ndef'
        (out/name).write_bytes(record)
        compressed=blob[offsets[i-1]:offsets[i]]
        assert compressed==(root/'p4x_bgra8888_zlib'/(flavor+'.p4a.zlib')).read_bytes()
        image=zlib.decompress(compressed)
        width,height=struct.unpack_from('<HH',image,8)
        assert 0<width<=1024 and 0<height<=1024
        w.writerow([text,r['中文名称'],flavor,name,width,height,hashlib.sha256(image).hexdigest()])
