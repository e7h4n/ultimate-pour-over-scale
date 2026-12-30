"""Build the local catalog, retaining original compressed pixels and validating headers."""
import csv, sys, struct, zlib
from pathlib import Path

def catalog(root, target):
    rows=list(csv.DictReader((root/'catalog.csv').open(encoding='utf-8-sig')))
    assert len(rows)==73 and len({r['资产ID'] for r in rows})==73
    offsets=[0]
    pixels=bytearray()
    limit=0
    for i,row in enumerate(rows,1):
        assert i==int(row['编号'])
        z=(root/'p4x_bgra8888_zlib'/(row['资产ID']+'.p4a.zlib')).read_bytes()
        raw=zlib.decompress(z)
        magic,v,fmt,role,flags,w,h=struct.unpack_from('<4sBBBBHH',raw)
        assert (magic,v,fmt)==(b'P4FA',1,1) and w and h and len(raw)==16+4*w*h
        pixels.extend(z);offsets.append(len(pixels));limit=max(limit,len(raw))
    target.mkdir(exist_ok=True,parents=True)
    (target/'float_flavor.bin').write_bytes(pixels)
    (target/'flavor_index.h').write_text(
        '#define ART_LIMIT %d\nstatic const uint32_t art_offsets[]={%s};\n' %
        (limit,','.join(map(str,offsets))))
    print('Validated',len(rows),'P4FA BGRA8888 assets,',len(pixels),'bytes, scratch',limit)

if __name__=='__main__':catalog(Path(sys.argv[1]),Path(sys.argv[2]))
