// SPDX-License-Identifier: Apache-2.0
#include "sdio_slot.h"

static void put32(uint8_t *p, uint32_t x)
{
    for (int i=0; i<4; i++) p[i]=(uint8_t)(x>>(8*i));
}
static uint32_t get32(const uint8_t *p)
{
    return p[0] | ((uint32_t)p[1]<<8) | ((uint32_t)p[2]<<16) | ((uint32_t)p[3]<<24);
}

// The fixed Float v1 prefix participates in the CRC but occupies no registers.
static uint16_t slot_crc(const uint8_t *slot)
{
    static const uint8_t prefix[]={0xfb,0x5a,1};
    uint16_t crc=0xffff;
    for (unsigned i=0; i<sizeof prefix+13; ++i) {
        uint8_t byte = i < sizeof prefix ? prefix[i] : slot[i-sizeof prefix];
        crc ^= (uint16_t)byte<<8;
        for (unsigned j=0;j<8;++j)
            crc=(uint16_t)((crc<<1) ^ ((crc&0x8000)?0x1021:0));
    }
    return crc;
}

void slot_encode(uint8_t slot[SLOT_BYTES], packet_t p, uint32_t seq)
{
    slot[0]=p.type;
    put32(slot+1,p.id);
    put32(slot+5,p.tds_milli);
    put32(slot+9,seq);
    uint16_t crc=slot_crc(slot);
    slot[13]=(uint8_t)crc;
    slot[14]=crc>>8;
    slot[15]=0;
}

bool slot_decode(const uint8_t slot[SLOT_BYTES], uint8_t type, uint32_t *seen, packet_t *out)
{
    if ((type!=ARM && type!=TDS) || slot[0]!=type || slot[15]) return false;
    uint32_t seq=get32(slot+9);
    if (!seq || seq==*seen || slot_crc(slot)!=(slot[13] | slot[14]<<8)) return false;
    *out=(packet_t){type,get32(slot+1),(int32_t)get32(slot+5)};
    *seen=seq;
    return true;
}
