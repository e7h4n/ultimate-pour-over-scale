// SPDX-License-Identifier: Apache-2.0
#pragma once
#include <stdbool.h>
#include <stdint.h>

// Function 1 shared registers 32..47 (0x9c) and 48..63 (0xac).
enum { ARM_REG=32, TDS_REG=48, SLOT_BYTES=16, SLOT_ADDR=0x9c };
enum { ARM='A', TDS='T' };
// ARM id 0 disarms the reader. TDS is in 0.001 percentage points.
typedef struct { uint8_t type; uint32_t id; int32_t tds_milli; } packet_t;

void slot_encode(uint8_t slot[SLOT_BYTES], packet_t p, uint32_t seq);
bool slot_decode(const uint8_t slot[SLOT_BYTES], uint8_t type, uint32_t *seen, packet_t *out);
