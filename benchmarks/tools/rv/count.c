// SPDX-License-Identifier: GPL-2.0-or-later
// For the QEMU 7.2 plugin API. Single guest thread. Count only FX instructions.
#include "qemu-plugin.h"
#ifdef FLOAT_RV_REFERENCE
#include "pie_cost.h"
#endif
#include <stdio.h>
#include <stdlib.h>
QEMU_PLUGIN_EXPORT int qemu_plugin_version = QEMU_PLUGIN_VERSION;
static uint64_t count, start, end;
static void translate(qemu_plugin_id_t id, struct qemu_plugin_tb *tb) {
    uint64_t n=0;
    for (size_t i=0; i<qemu_plugin_tb_n_insns(tb); i++) {
        uint64_t pc=qemu_plugin_insn_vaddr(qemu_plugin_tb_get_insn(tb,i));
        n+=pc>=start && pc<end;
#ifdef FLOAT_RV_REFERENCE
        // Both assembly kernels are unrolled. Count one body per entry.
        if (pc==FLOAT_PACK_ADDR) n+=FLOAT_PACK_COUNT;
        if (pc==FLOAT_WET_ADDR) n+=FLOAT_WET_COUNT;
#endif
    }
    if(n) qemu_plugin_register_vcpu_tb_exec_inline(tb,QEMU_PLUGIN_INLINE_ADD_U64,&count,n);
}
static void delimiter(qemu_plugin_id_t id,unsigned vcpu,int64_t num,
                      uint64_t frame,uint64_t us,uint64_t stage,uint64_t slot,
                      uint64_t a4,uint64_t a5,uint64_t a6,uint64_t a7) {
    if(num!=172) return;
    if(!slot) printf("%u,%u,%u",(unsigned)frame,(unsigned)us,(unsigned)stage);
    else printf(",%" PRIu64 "%s",count,slot==7?"\n":"");
    count=0;
}
QEMU_PLUGIN_EXPORT int qemu_plugin_install(qemu_plugin_id_t id,const qemu_info_t *info,int argc,char **argv) {
    if(argc!=2) return 1;
    start=strtoull(argv[0]+3,NULL,16); end=strtoull(argv[1]+3,NULL,16);
    if(!start || end<=start) return 1;
    setvbuf(stdout,NULL,_IOLBF,0);
    puts("frame,us,stage,update,p0a,p0b,p1a,p1b,p2a,p2b");
    qemu_plugin_register_vcpu_tb_trans_cb(id,translate);
    qemu_plugin_register_vcpu_syscall_cb(id,delimiter);
    return 0;
}
