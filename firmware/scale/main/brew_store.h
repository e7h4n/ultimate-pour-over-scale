// SPDX-License-Identifier: Apache-2.0
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>

#define CUP_BLOCK 32768u
#define CUP_SLOTS 240u
#define CUP_LIMIT 8u
#define CUP_START 128u
typedef struct {
    uint32_t dt_gap; // microseconds from onset, bit 31 marks a sample gap
    int32_t a, b;
} pair_record;
#define CUP_MAX_SAMPLES ((CUP_LIMIT*CUP_BLOCK-CUP_START)/sizeof(pair_record))
enum { CUP_ABORT=1, CUP_MANUAL, CUP_LIFT };
typedef struct __attribute__((packed)) {
    uint32_t magic, id;
    int64_t onset, end, interrupt;
    int32_t zero[2], water, out;
    uint32_t n, interrupt_after;
    uint16_t dose;
    uint8_t kind, gap, interrupted, interrupt_gap, reserved[2];
    uint32_t payload_crc, header_crc;
} cup_header;
typedef struct __attribute__((packed)) {
    int64_t us;
    uint32_t tds, gap, id, crc;
} cup_tail;
_Static_assert(sizeof(cup_header)==72 && sizeof(cup_tail)==24 && sizeof(pair_record)==12, "format v1");
typedef struct {
    void *ctx;
    bool (*read)(void *,size_t,void *,size_t);
    bool (*write)(void *,size_t,const void *,size_t);
} brew_device;

bool brew_find_free(brew_device *dev,uint32_t id,unsigned *slot);
bool brew_save(brew_device *dev,unsigned slot,cup_header *h,const pair_record *records);
bool brew_tds(brew_device *dev,unsigned slot,cup_tail *t);
bool brew_csv(brew_device *dev,uint32_t id,FILE *out);
bool brew_command(brew_device *dev,const char *cmd,FILE *out);
