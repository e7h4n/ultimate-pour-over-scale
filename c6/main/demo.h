// SPDX-License-Identifier: Apache-2.0
// Adapter for the BLE callbacks of coffee-watch. No watch GUI, accounts or cloud code.
#pragma once
#include "difluid_rs.h"
typedef enum {DE_SCALE_UP,DE_SCALE_DOWN,DE_RS_UP,DE_RS_DOWN,DE_SCALE,DE_RS,DE_ERROR,DE_RESET,DE_READY} demo_event_kind_t;
typedef struct {
    demo_event_kind_t kind;
    unsigned epoch;
    int64_t us;
    union {
        struct { int32_t ch0_cg, ch1_cg; } scale;
        rs_event_t rs;
        char error[64];
    } data;
} demo_event_t;
void demo_post(const demo_event_t *event);
void transport_init(void);
void transport_find_scale(void);
void transport_find_rs(void);
void transport_drop_rs(void);
void wifi_setup_register(void);
void wifi_setup_reset(int reason);
void wifi_setup_synced(uint8_t own_type);
