# SPDX-License-Identifier: Apache-2.0
"""Each P4 kernel is straight-line. Count linked machine instructions once.
The RV32 guest substitutes byte-equivalent scalar arithmetic for XespV.
Its own arithmetic is outside the measured addresses.
"""
import subprocess,sys,re
from pathlib import Path
from elftools.elf.elffile import ELFFile
image, out=map(Path,sys.argv[1:3])
with image.open("rb") as f:
    elf=ELFFile(f)
    symbols=elf.get_section_by_name('.symtab')
    entries=[]
    for name in ("float_pack","float_wet"):
        sym,=symbols.get_symbol_by_name(name)
        start=sym["st_value"]
        end=start+sym["st_size"]
        asm=subprocess.check_output(["riscv32-esp-elf-objdump","-d","--start-address="+hex(start),"--stop-address="+hex(end),str(image)],text=True)
        rows=re.findall(r'^\s*([0-9a-f]+):\s+([0-9a-f]+)\s+([.\w]+)\s*([^\n]*)$',asm,re.M)
        assert rows and rows[-1][2]=='ret',asm[-140:]
        assert all(op.startswith('esp.') or op=='li' for _,_,op,_ in rows[:-1])
        assert sum(len(code)//2 for _,code,_,_ in rows)==end-start
        (out/(name+".asm")).write_text('\n'.join(" ".join(row) for row in rows)+'\n')
        print(name,hex(start),len(rows),'linked instructions per call including ret')
        entries.append(f'#define {name.upper()}_ADDR {hex(start)}u\n#define {name.upper()}_COUNT {len(rows)}u\n')
    (out/'pie_cost.h').write_text(''.join(entries))
