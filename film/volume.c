/* SPDX-License-Identifier: Apache-2.0 */
#include "fx_demo.h"
#include <stdio.h>

/* Sample the same session as fx_sim for the liquid mesh. */
int main(void) {
    fx_demo_start();
    fx_input_t input;
    float dt = 1.0f / 24.0f;
    float t = 0;
    for (int n = 0; n < 96 * 24; ++n, t += dt) {
        fx_demo_step(dt, fx_demo_hand(t), &input);
        printf("%.5f\n", input.out);
    }
    return 0;
}
