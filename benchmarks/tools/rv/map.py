# SPDX-License-Identifier: Apache-2.0
"""Reuse the *linked* FX machine code in a local RV32 guest. Does not run IDF."""
import sys
from pathlib import Path
from hashlib import sha256
from elftools.elf.elffile import ELFFile

image, out = map(Path,sys.argv[1:3])
with image.open('rb') as src:
    elf=ELFFile(src)
    sym=elf.get_section_by_name('.symtab')
    def get(name):
        (one,)=sym.get_symbol_by_name(name)
        return one['st_value']
    code=elf.get_section_by_name('.iram0.text')
    first=get('to')
    last=get('fx_work')+sym.get_symbol_by_name('fx_work')[0]['st_size']
    assert code['sh_addr']<=first<get('fx_init')<get('fx_work')<last<=code['sh_addr']+code['sh_size']
    raw=code.data()[first-code['sh_addr']:last-code['sh_addr']]
    (out/'fx.raw').write_bytes(raw)
    data=elf.get_section_by_name('.dram0.data')
    (out/'data.raw').write_bytes(data.data())
    bss=elf.get_section_by_name('.dram0.bss')
    ext=elf.get_section_by_name('.ext_ram.bss')
    gp=get('__global_pointer$')
    if len(sys.argv)>3:
        with (out/'replay').open('rb') as f:
            guest=ELFFile(f)
            s=guest.get_section_by_name('.fxcode')
            assert s['sh_addr']==first and s.data()==raw
            assert guest.get_section_by_name('.fxdata').data()==data.data()
            assert guest.get_section_by_name('.symtab').get_symbol_by_name('__p4gp')[0]['st_value']==gp
            print('FX segment identical to RAM ELF, bytes',len(raw),'sha256',sha256(raw).hexdigest())
        sys.exit(0)
    ld=[f'SECTIONS {{ __p4gp = {gp};',f'__fx_begin = {first}; __fx_end = {last};']
    # Only call the display functions. No ROM / device images needed. For libc
    # and math, branch to the matching RV32 toolchain libraries outside the counter.
    asm=[]
    for name in ('fx_init','fx_target','fx_update','fx_work','fx_black'):
        assert first <= get(name)<last
        ld.append(f'{name} = {get(name)};')
    def sec(name,addr,flags,body):
        ld.append(f'.{name} {addr} : {{ KEEP(*(.{name})) }}')
        asm.extend([f'.section .{name},"{flags}"',body])
    libs=['memset','__divdi3','memcpy','memcmp','strcpy','floorf','ceilf','cosf','sinf','expf','fmodf','powf']
    if sym.get_symbol_by_name('float_pack'):
        libs.extend(['float_pack','float_wet'])
    for name in sorted(libs,key=get):
        addr=get(name)
        assert not first<=addr<last
        sec('call_'+name,addr,'ax','tail '+name)
    sec('fxcode',first,'ax',f'.incbin "{out}/fx.raw"')
    sec('fxdata',data['sh_addr'],'aw',f'.incbin "{out}/data.raw"')
    for name,s in [('fxbss',bss),('fxext',ext)]:
        ld.append(f'.{name} {s["sh_addr"]} (NOLOAD) : {{ . += {s["sh_size"]}; }}')
    ld.append('} INSERT AFTER .bss;')
    (out/'map.ld').write_text('\n'.join(ld)+'\n')
    (out/'map.S').write_text('\n'.join(asm)+'\n')
