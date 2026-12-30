// SPDX-License-Identifier: Apache-2.0
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>

// One NFC Forum Type 2 tag, pages 4..7. Return the 1-based catalog number or zero.
unsigned tag_flavor(const uint8_t *page, size_t size);
typedef bool (*nci_send_t)(const uint8_t *frame, size_t size);
typedef bool (*nci_receive_t)(uint8_t *frame, unsigned timeout_ms);
unsigned pn7160_read(nci_send_t send, nci_receive_t receive);
