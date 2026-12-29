/* SPDX-License-Identifier: Apache-2.0 */
#pragma once
#include <stdbool.h>
#include <stdint.h>
#if defined(FLOAT_HOST) || defined(FLOAT_RV_REFERENCE)
// Portable lane semantics only. The real XespV instructions are in float_pie.S.
#ifdef FLOAT_RV_REFERENCE
#define PIE_API
#else
#define PIE_API static inline
#endif
PIE_API void float_pack(const uint16_t *p, uint8_t *q, const uint16_t *cap)
{
    for (int i=0; i<576; ++i) q[i]=(uint8_t)(p[i]>*cap ? *cap : p[i]);
}
PIE_API void float_wet(const uint32_t *a, const uint32_t *b, uint32_t *o, const uint32_t *m)
{
    for (int i=0; i<32; ++i) {
        uint32_t v=b[i];
        for (int j=0; j<2; ++j) {
            v=(a[i]&v)+((((a[i]^v)&m[0])>>1)&m[1]);
        }
        o[i]=v;
    }
}
#undef PIE_API
#else
void float_pack(const uint16_t *p, uint8_t *q, const uint16_t *cap);
void float_wet(const uint32_t *a, const uint32_t *b, uint32_t *o, const uint32_t *m);
#endif
_Alignas(16) static const uint16_t pie_cap=255;
_Alignas(16) static const uint32_t pie_masks[2]={0xfefefefeu,0x7f7f7f7fu};
// Run on the RAM image before enabling the screen. Exercise every u16 value
// and every ordered u8 pair. Scramble lane order to expose byte permutations.
static inline bool pie_check(void)
{
    _Alignas(16) uint16_t in[576];
    _Alignas(16) uint8_t out[576];
    _Alignas(16) uint32_t a[32],b[32],o[32];
    for (unsigned n=0; n<65536; n+=576) {
        for (unsigned i=0; i<576; ++i) in[i]=(uint16_t)((n+i)*25173u+13849u);
        float_pack(in,out,&pie_cap);
        for (unsigned i=0; i<576; ++i) if (out[i]!=(in[i]>255?255:in[i])) return false;
    }
    for (unsigned n=0; n<65536; n+=128) {
        for (unsigned i=0; i<128; ++i) {
            uint16_t x=(uint16_t)((n+i)*25173u+13849u);
            ((uint8_t *)a)[i]=(uint8_t)(x>>8);
            ((uint8_t *)b)[i]=(uint8_t)x;
        }
        float_wet(a,b,o,pie_masks);
        for (unsigned i=0; i<128; ++i) {
            int x=((uint8_t *)a)[i], y=((uint8_t *)b)[i];
            if (((uint8_t *)o)[i]!=(3*x+y)/4) return false;
        }
    }
    return true;
}
