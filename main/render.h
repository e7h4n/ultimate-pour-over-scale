// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "fx.h"

typedef enum { ST_IDLE, ST_BREW, ST_RESULT, ST_RESULT_TDS, ST_OFF } render_stage_t;
extern const char *const render_stage_names[];
static inline render_stage_t render_stage(bool on, const fx_input_t *in)
{
    if (!on) return ST_OFF;
    if (in->mode == FX_BREW) return ST_BREW;
    if (in->mode == FX_DONE) return in->tds > 0 ? ST_RESULT_TDS : ST_RESULT;
    return ST_IDLE;
}

bool render_init(void);
bool render_start_worker(void);
// Draw into the back buffer and return elapsed microseconds. Pass NULL for
// a black frame. The caller controls when to present the finished frame.
uint32_t render_frame(const fx_input_t *in, uint32_t *update_us);
