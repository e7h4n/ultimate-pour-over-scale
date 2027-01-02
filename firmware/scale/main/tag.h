// SPDX-License-Identifier: Apache-2.0
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>

// One NFC Forum Type 2 tag, pages 4..7.
//   "F35:01".."F35:73" -> 1..73 (73-asset catalog)
//   "F35:R1".."F35:RD" -> TAG_RECIPE_BASE + 1..13 (curated multi-layer bean recipes)
// Returns 0 on invalid tag.
#define TAG_RECIPE_BASE 100u
unsigned tag_flavor(const uint8_t *page, size_t size);
typedef bool (*nci_send_t)(const uint8_t *frame, size_t size);
typedef bool (*nci_receive_t)(uint8_t *frame, unsigned timeout_ms);
unsigned pn7160_read(nci_send_t send, nci_receive_t receive);
