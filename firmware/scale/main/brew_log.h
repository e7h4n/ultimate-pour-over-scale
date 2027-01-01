// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "brew_store.h"
#include "scale.h"

// Both interpolated ADS1232 windows share a single centroid.
typedef struct {
    int64_t us;
    int32_t filter_cg, server_cg;
    bool sample, gap;
} input_pair_t;

typedef struct {
    input_pair_t sample;
    int64_t onset_us, end_us;
    uint32_t cup, tds_milli;
    int32_t zero[2], water, out;
    uint16_t dose_dg;
    flow_state_t state;
    bool interrupted, automatic;
} brew_event_t;

// Single producer. Only pass copies across tasks, never the live scale.
brew_event_t brew_event(const scale_t *s, input_pair_t sample);

typedef struct {
    input_pair_t history[CW_POUR_WEIGHTS];
    unsigned next, count;
    pair_record *records;
    cup_header head;
    uint32_t cup;
    unsigned slot;
    bool active, done, gap;
} brew_log_t;

// Single producer/single writer. A new cup starts only if a block is available.
bool brew_log_write(brew_log_t *log, const brew_event_t *event, brew_device *device);
