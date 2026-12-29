// SPDX-License-Identifier: Apache-2.0
// Standalone RV32 userspace harness. Reuses objects from the RAM firmware build.
// Run both parts in sequence for counting, then combine with a barrier per pass.
#include "scenario.h"
#ifdef FLOAT_RV_REFERENCE
#include "float_pie.h"
#endif
#include <stdint.h>
#include <reent.h>
struct _reent *__getreent(void) {return _impure_ptr;}
static scale_t scale;
static _Alignas(16) uint8_t pool[12 * 1024 * 1024];
static size_t pos;
static _Alignas(16) uint8_t fb[2][FX_W*FX_LINE_BYTES];

static void *arena(size_t n) {
    n = (n+15) & ~(size_t)15;
    if (n > sizeof pool - pos) return NULL;
    pos += n;
    return pool + pos - n;
}
bool inputs_pair(int64_t us, int32_t a, int32_t b, bool valid) {
    return scale_sample(&scale, us, a, b, false, valid);
}
// Use getpid as an inert delimiter for the QEMU user-mode plugin.
static void mark(unsigned f, unsigned us, unsigned stage, unsigned part) {
    register unsigned a0 asm("a0") = f, a1 asm("a1") = us;
    register unsigned a2 asm("a2") = stage, a3 asm("a3") = part;
    register unsigned a7 asm("a7") = 172;
    asm volatile("ecall" : "+r"(a0) : "r"(a1),"r"(a2),"r"(a3),"r"(a7) : "memory");
}
int simulate(void) {
    const fx_alloc_t alloc = {arena, arena};
    if (!fx_init(&alloc) || FX_PASSES!=3) return 1;
    const int64_t epoch=1000000;
    scale_init(&scale,0,123);
    fx_black(fb[0]); fx_black(fb[1]);
    unsigned pairs=0;
    int finger=0, up=0;
    bool got=false;
    const unsigned period_ns = 16576300 * STEP;
    const float dt=period_ns*1e-9f;
    for (unsigned f=0;;f++) {
        unsigned us=(uint64_t)f*period_ns/1000;
        if (us>=RUN_US) break;
        while (pairs < PAIRS && pairs*PERIOD_US<=us)
            if (!sample_at(epoch,pairs++)) return 2;
        if (us>=88000000 && !got) {
            got=scale_tds(&scale,(packet_t){TDS,scale_waiting(&scale),1300,0});
            if (!got || scale.water!=25500 || scale.out!=22220) return 3;
        }
        int side=hand(us/1000);
        if (side) {if (!finger) finger=side; up=0;}
        else if (finger && ++up>=3) finger=0;
        fx_input_t in;
        bool on=scale_frame(&scale,epoch+us,f*dt,dt,finger,&in);
        unsigned stage=!on ? 4 : in.mode==FX_IDLE ? 0 : in.mode==FX_BREW ? 1 : in.tds>0 ? 3 : 2;
        uint8_t *back=fb[f&1];
        mark(f,us,stage,0);
        if (on) {fx_target(back); fx_update(&in);}
        else fx_black(back);
        mark(f,us,stage,1);
        for (int pass=0;pass<FX_PASSES;pass++) {
            for (int k=0;k<2;k++) {
                if (on) fx_work(pass,k,2,back);
                mark(f,us,stage,2+pass*2+k);
            }
        }
    }
    return pairs==PAIRS && got && scale.f.state==FLOW_OFF ? 0 : 4;
}

asm(".section .text.start, \"ax\"\n.globl _start\n_start:\n"
    ".option push\n.option norelax\nla gp,__p4gp\n.option pop\n"
    "call simulate\nli a7,93\necall\n.previous\n");
