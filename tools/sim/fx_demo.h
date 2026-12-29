/* SPDX-License-Identifier: Apache-2.0 */
#pragma once
#include "fx.h"

/* Something to show without load cells (all made up): 15 g of ground coffee lie on the scale; some seconds after
 * the tare, or after 15 s without a press, somebody pours 255 g in three pours, the dripper draining through the
 * bed, and lifts the dripper after 70 s; 8 s later the strength of the brew comes in (1.30 %, every other brew).
 * The scale itself is the real thing (flow.h) and takes the two buttons from the caller. */
void fx_demo_start(void);
/** Advance by `dt` seconds with this button held (0 = none, 1 = left, 2 = right) and fill in what the picture
 *  shows. False while the scale is switched off: then nothing is to be drawn but black (fx_black). */
bool fx_demo_step(float dt, int press, fx_input_t *in);
/** A made-up hand for fx_demo_step, `seconds` after fx_demo_start(): it starts, pauses and resets the stopwatch,
 *  tares, lets the brew pass, goes back to the idle state from the result and switches off. */
#define FX_TOUR_SECONDS 105.0f
int fx_demo_hand(float seconds);
