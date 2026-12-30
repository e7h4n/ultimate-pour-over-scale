// SPDX-License-Identifier: Apache-2.0
#pragma once
#include <stdint.h>
#include <stdbool.h>
void reader_init(void);
bool reader_touch(bool down, uint16_t y, bool free_to_scan);
void reader_update(bool free_to_scan);
bool reader_idle(void);
void reader_overlay(uint8_t *frame);
