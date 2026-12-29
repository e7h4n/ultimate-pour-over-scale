#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Inspect builds, copy only the checked RAM images. No device access."""
from pathlib import Path
from hashlib import sha256
import subprocess, sys, re
from elftools.elf.elffile import ELFFile

def verify(name,folder,speed,half):
    config=(folder/'sdkconfig').read_text().splitlines()
    cache=(folder/'CMakeCache.txt').read_text()
    assert bool(re.search(r'^FLOAT_HALF_RATE:[^=]+=ON$',cache,re.M))==half
    for cfg in ('IDF_TARGET="esp32p4"','ESP32P4_REV_MIN_FULL=300','APP_BUILD_TYPE_RAM=y','PM_ENABLE=y','SPIRAM_MEMTEST=y',
                'SPIRAM_SPEED='+str(speed),'ESP_DEFAULT_CPU_FREQ_MHZ=400'):
        assert "CONFIG_"+cfg in config,cfg
    assert not {'CONFIG_PM_DFS_INIT_AUTO=y','CONFIG_FLOAT_UART1=y'} & set(config)
    with (folder/'p4_link_r1.elf').open('rb') as f:
        elf=ELFFile(f)
        ext=elf.get_section_by_name('.ext_ram.bss')
        assert ext is None or not ext['sh_size'], "Static external BSS shortens P4's protected RAM window on IDF 5.5.7"
        sym=elf.get_section_by_name('.symtab')
        assert sym.get_symbol_by_name('__wrap_esp_flash_init_default_chip')
        assert not sym.get_symbol_by_name("bootloader_flash_unlock_default")
        unlock,=sym.get_symbol_by_name("bootloader_flash_unlock")
        section=elf.get_section(unlock['st_shndx'])
        offset=unlock['st_value']-section['sh_addr']
        assert section.data()[offset:offset+unlock['st_size']]==bytes.fromhex('01458280') # li a0,0 / ret
        assert not any(s.name.startswith('nvs_') for s in sym.iter_symbols())
        a,=sym.get_symbol_by_name('draw_arena')
        assert a['st_size']==172016 and elf.get_section(a['st_shndx']).name=='.dram0.bss'
        heap=sym.get_symbol_by_name('_heap_start')[0]['st_value']
        assert 0x4ff20000<heap<0x4ffaefc0
        if half: assert sym.get_symbol_by_name('p4_link_panel_wait_frame')
        print(f'{name}   P4 v3.x   PSRAM {speed} MHz   internal arena {a["st_size"]} B   static SRAM tail {0x4ffaefc0-heap} B')
    image=folder/'p4_link_r1.bin'
    meta=subprocess.check_output(['esptool.py','--chip','esp32p4','image_info','--version','2',str(image)],text=True)
    assert 'Minimal chip revision: v3.0' in meta and 'Maximal chip revision: v3.99' in meta
    assert meta.count('(valid)')==2 and 'ESP32P4 image header' in meta
    buf=image.read_bytes()
    # Bounds used by the original R1 ROM RAM loader
    from esptool.bin_image import LoadFirmwareImage
    rom=LoadFirmwareImage('esp32p4',str(image))
    for seg in rom.segments:
        assert any(a<=seg.addr and seg.addr+len(seg.data)<=b for a,b in [
            (0x4ff00000,0x4ffa9000),(0x30100000,0x30102000),(0x50108000,0x5010fa80)])
    assert any(seg.addr<=rom.entrypoint<seg.addr+len(seg.data) for seg in rom.segments)
    dest=Path('ram')/(name+'-RAM-ONLY.bin')
    dest.write_bytes(buf)
    print('  RAM config, explicit PM, RAM bounds OK, no-op unlock, flash init wrapper, no NVS symbols, checksum and image digest OK')
    print(' ',len(buf),'B',sha256(buf).hexdigest())
if __name__=='__main__':
    if Path('main/float_pie.S').exists():
        if len(sys.argv)!=2 or not __debug__: sys.exit('verify_images.py BUILD_DIR')
        verify('pie-60-400_200-ps200',Path(sys.argv[1]),200,False)
        sys.exit(0)
    if len(sys.argv)!=6 or not __debug__: sys.exit('verify_images.py PRIMARY_BUILD HALF_BUILD PS80_BUILD TILES_BUILD TILES_HALF_BUILD')
    verify('primary-60-400_200-ps200',Path(sys.argv[1]),200,False)
    verify('half-30-400_200-ps200',Path(sys.argv[2]),200,True)
    verify('diagnostic-60-200_100-ps80',Path(sys.argv[3]),80,False)
    verify('tiles-60-400_200-ps200',Path(sys.argv[4]),200,False)
    verify('tiles-half-30-400_200-ps200',Path(sys.argv[5]),200,True)
