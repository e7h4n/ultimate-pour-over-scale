// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "wire.h"
#include <string.h>

// C6 shared registers 32..47 carry ARM, 48..63 carry TDS. ESP-IDF v5.5.7
// sdio_slave_ll maps them to function 1 offsets 0x9c and 0xac.
// Each slot has one writer. Include the sequence in the existing Float CRC.
// Recreate the constant 3-byte wire prefix locally to fit a 16-byte CMD53.
enum { ARM_REG=32, TDS_REG=48, SLOT_BYTES=16, SLOT_ADDR=0x9c };
_Static_assert(PACKET_BYTES == 18, "review SDIO format when changing wire protocol");

static inline void slot_encode(uint8_t slot[SLOT_BYTES], packet_t p, uint32_t seq)
{
    uint8_t bytes[PACKET_BYTES];
    p.b=(int32_t)seq;
    wire_encode(bytes,p);
    memcpy(slot,bytes+3,15);
    slot[15]=0;
}

static inline bool slot_decode(const uint8_t slot[SLOT_BYTES], uint8_t type, uint32_t *seen,
                               packet_t *out)
{
    decoder_t d={0};
    packet_t p={0};
    uint8_t bytes[PACKET_BYTES]={0xfb,0x5a,1};
    if (slot[0]!=type || slot[15]) return false;
    memcpy(bytes+3,slot,15);
    for (unsigned i=0;i<PACKET_BYTES;i++) {
        if (wire_push(&d,bytes[i],&p) && i==PACKET_BYTES-1 &&
            p.type==type && p.b && (uint32_t)p.b!=*seen) {
            *seen=(uint32_t)p.b;
            p.b=0;
            *out=p;
            return true;
        }
    }
    return false;
}
