// SPDX-License-Identifier: Apache-2.0
#include "wire.h"
#include <string.h>

static void put32(uint8_t *p, uint32_t x) {
    for (int i=0; i<4; i++) p[i]=(uint8_t)(x>>(8*i));
}
static uint32_t get32(const uint8_t *p) {
    return p[0] | ((uint32_t)p[1]<<8) | ((uint32_t)p[2]<<16) | ((uint32_t)p[3]<<24);
}
static uint16_t crc16(const uint8_t *p) {
    uint16_t crc=0xffff;
    for (int i=0; i<16; i++) {
        crc ^= p[i]<<8;
        for (int j=0; j<8; j++) crc=(uint16_t)((crc<<1) ^ ((crc&0x8000)?0x1021:0));
    }
    return crc;
}
void wire_encode(uint8_t *p, packet_t v) {
    p[0]=0xfb; p[1]=0x5a; p[2]=1; p[3]=v.type;
    put32(p+4,v.id); put32(p+8,v.a); put32(p+12,v.b);
    uint16_t c=crc16(p);
    p[16]=c; p[17]=c>>8;
}
bool wire_push(decoder_t *d, uint8_t c, packet_t *out) {
    uint8_t *p=d->data;
    if (!d->n && c!=0xfb) return false;
    p[d->n++]=c;
    if (d->n<PACKET_BYTES) return false;
    if (p[1]==0x5a && p[2]==1 && crc16(p)==(p[16]|p[17]<<8)) {
        *out=(packet_t){p[3],get32(p+4),(int32_t)get32(p+8),(int32_t)get32(p+12)};
        d->n=0;
        return true;
    }
    unsigned i=1;
    while (i<PACKET_BYTES && p[i]!=0xfb) i++;
    d->n=PACKET_BYTES-i;
    memmove(p,p+i,d->n);
    return false;
}
