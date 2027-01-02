// SPDX-License-Identifier: Apache-2.0
#pragma once
#include <stdint.h>
#include <stdbool.h>
void reader_init(void);
bool reader_touch(bool down, uint16_t y, bool free_to_scan);
void reader_update(bool free_to_scan);
bool reader_idle(void);
bool reader_showing_card(void);
/* Dismiss flavor card immediately (e.g. right-tap tare with dosing tray), keeping bound bean_id. */
bool reader_dismiss_card(void);
/* Catalog ID (1..73) of the most recently recognized bean tag, or 0 if none. */
uint8_t reader_bean_id(void);
void reader_overlay(uint8_t *frame);
