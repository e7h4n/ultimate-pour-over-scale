// SPDX-License-Identifier: Apache-2.0
#pragma once
#include <stdbool.h>
#include <stdint.h>
// Each packet carries its type, cup ID (or scale packet sequence), and two signed fields.
// W: total + server, F: independent filter + server, units 0.01g. X: sensor invalid.
// A: arm DiFluid (cup ID 0 disarms). T: TDS in 0.001 percentage points.
enum { PAIR_TOTAL='W', PAIR_FILTER='F', PAIR_ERROR='X', ARM='A', TDS='T', PACKET_BYTES=18 };
typedef struct { uint8_t type; uint32_t id; int32_t a, b; } packet_t;
typedef struct { uint8_t data[PACKET_BYTES]; unsigned n; } decoder_t;
void wire_encode(uint8_t *p, packet_t v);
bool wire_push(decoder_t *d, uint8_t c, packet_t *out);
