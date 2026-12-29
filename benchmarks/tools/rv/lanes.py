# SPDX-License-Identifier: Apache-2.0
"""Small semantic audit of the exact disassembly. This is not a hardware test.
Bounded to the instructions of the two kernels, in their actual register order.
"""
import sys,struct
from pathlib import Path
base=Path(sys.argv[1] if len(sys.argv)>1 else "checks")
def code(name):
    ins=[]
    for line in (base/(name+'.asm')).read_text().splitlines():
        _,_,op,*s=line.split()
        ins.append((op,s[0].split(',') if s else []))
    return ins
def run(ins, args, sign=False):
    sar=5
    q={}
    loc={f'a{i}':memoryview(arg) for i,arg in enumerate(args)}
    for op,regs in ins:
        if op=='ret':
            assert sar==5
            return
        a=regs[0]
        if op=='li':
            loc[a]=int(regs[1])
        elif op=='esp.movx.r.sar': loc[a]=sar
        elif op=='esp.movx.w.sar': sar=loc[a]
        elif op in ('esp.vld.128.ip','esp.vst.128.ip','esp.vldbc.16.ip','esp.vldbc.32.ip'):
            b=regs[1]; step=int(regs[2])
            if op=='esp.vst.128.ip': loc[b][:16]=q[a]
            else:
                n=int(op.split('.')[2])//8
                assert len(loc[b])>=n
                q[a]=bytes(loc[b][:n])*(16//n)
            loc[b]=loc[b][step:]
        elif op=='esp.vunzip.8':
            b=regs[1]; x=q[a]+q[b]
            q[a],q[b]=x[::2],x[1::2]
        elif op=='esp.vsr.u32':
            v=struct.unpack('<4i' if sign else '<4I',q[regs[1]])
            q[a]=struct.pack('<4I',*((x>>sar)&0xffffffff for x in v))
        else:
            x,y=q[regs[1]],q[regs[2]]
            if op=='esp.vmin.u16':
                q[a]=struct.pack('<8H',*map(min,struct.unpack('<8H',x),struct.unpack('<8H',y)))
            elif op=='esp.vadd.u32':
                q[a]=struct.pack('<4I',*(i+j for i,j in zip(struct.unpack('<4I',x),struct.unpack('<4I',y))))
            elif op=='esp.xorq': q[a]=bytes(i^j for i,j in zip(x,y))
            elif op=='esp.andq': q[a]=bytes(i&j for i,j in zip(x,y))
            else: raise AssertionError(op)
    raise AssertionError('no ret')
pack,wet=code('float_pack'),code('float_wet')
assert len(pack)==218 and len(wet)==127
for i in range(0,65536,576):
    v=[((i+j)*25173+13849)&65535 for j in range(576)]
    buf=bytearray(576)
    run(pack,[struct.pack('<576H',*v),buf,b'\xff\x00'])
    assert buf==bytes(min(x,255) for x in v)
for i in range(0,65536,128):
    v=[((i+j)*25173+13849)&65535 for j in range(128)]
    x=bytes(t>>8 for t in v); y=bytes(t&255 for t in v)
    ref=bytes((3*a+b)//4 for a,b in zip(x,y))
    for sign in [False,True]:
        buf=bytearray(128)
        run(wet,[x,y,buf,bytes([254]*4+[127]*4)],sign)
        assert buf==ref
print('Disassembly semantics OK, 65536 u16 inputs, 65536 ordered byte pairs, both shift fill conventions.')
