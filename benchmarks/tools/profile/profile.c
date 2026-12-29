// SPDX-License-Identifier: GPL-2.0-or-later
// RV32 FX per-PC profile for QEMU 7.2 on a single userspace vCPU.
// Replay the exact linked renderer and select the heavier part per barrier
// using a reference pass. Cross-check both reconstructed frame totals.
#include "qemu-plugin.h"
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
QEMU_PLUGIN_EXPORT int qemu_plugin_version = QEMU_PLUGIN_VERSION;
static uint64_t start,end;
typedef struct { uint64_t runs; unsigned *pc; unsigned n; } block;
static block *list[131072];
static unsigned len;
static uint64_t all[65536],bad[65536];
static unsigned fr,us,stage,slots[8],exp[8],include,big;
static FILE *reference;
static void translate(qemu_plugin_id_t id, struct qemu_plugin_tb *tb) {
    unsigned n=qemu_plugin_tb_n_insns(tb),k=0;
    unsigned *pc=malloc(n*sizeof *pc);
    for (unsigned i=0; i<n; i++) {
        uint64_t a=qemu_plugin_insn_vaddr(qemu_plugin_tb_get_insn(tb,i));
        if(a>=start && a<end) pc[k++]=a-start;
    }
    if(!k) {free(pc);return;}
    block *b=calloc(1,sizeof *b);
    b->pc=pc; b->n=k;
    if(len>=131072) abort();
    list[len++]=b;
    qemu_plugin_register_vcpu_tb_exec_inline(tb,QEMU_PLUGIN_INLINE_ADD_U64,&b->runs,1);
}
static void delimiter(qemu_plugin_id_t id,unsigned vcpu,int64_t num,
                      uint64_t frame,uint64_t t,uint64_t st,uint64_t slot,
                      uint64_t a4,uint64_t a5,uint64_t a6,uint64_t a7) {
    if(num!=172) return;
    if(!slot) {
        if (!frame) for (unsigned i=0; i<len; i++) list[i]->runs=0;
        if(fscanf(reference,"%u,%u,%u,%u,%u,%u,%u,%u,%u,%u",&fr,&us,&stage,&exp[1],&exp[2],&exp[3],&exp[4],&exp[5],&exp[6],&exp[7])!=10 || fr!=frame || us!=t || stage!=st) abort();
        unsigned total=exp[1]; slots[1]=1;
        for(int i=2; i<=6; i+=2) {
            slots[i]=(exp[i]>=exp[i+1]); slots[i+1]=!slots[i];
            total+=exp[i+slots[i+1]];
        }
        include=(st==1); big=(total>6630520);
        return;
    }
    uint64_t sum=0;
    for(unsigned i=0;i<len;i++) {
        block *b=list[i];
        uint64_t c=b->runs;
        if (!c) continue;
        sum+=c*b->n;
        if(include && slots[slot]) {
            for(unsigned j=0;j<b->n;j++) {
                all[b->pc[j]]+=c;
                if(big) bad[b->pc[j]]+=c;
            }
        }
        b->runs=0;
    }
    if(sum!=exp[slot]) {fprintf(stderr,"Mismatch %u %u %lu %u\n",fr,(unsigned)slot,sum,exp[slot]); abort();}
}
static void finish(qemu_plugin_id_t id,void *ud) {
    for(unsigned i=0;i<end-start;i++) if(all[i]) printf("%08x,%llu,%llu\n",(unsigned)start+i,(unsigned long long)all[i],(unsigned long long)bad[i]);
    fflush(stdout);
}
QEMU_PLUGIN_EXPORT int qemu_plugin_install(qemu_plugin_id_t id,const qemu_info_t *info,int argc,char **argv) {
    if(argc!=3) return 1;
    start=strtoull(argv[0]+3,NULL,16); end=strtoull(argv[1]+3,NULL,16);
    if(!start || end<=start || end-start>=65536) return 1;
    reference=fopen(argv[2]+4,"r"); char buf[160];
    if(!reference || !fgets(buf,160,reference)) return 1;
    qemu_plugin_register_vcpu_tb_trans_cb(id,translate);
    qemu_plugin_register_vcpu_syscall_cb(id,delimiter);
    qemu_plugin_register_atexit_cb(id,finish,NULL);
    return 0;
}
