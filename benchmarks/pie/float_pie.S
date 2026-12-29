/* SPDX-License-Identifier: Apache-2.0
 * ESP32-P4 HP cores with XespV. Internal SRAM buffers, 16-byte aligned.
 * Fixed trip counts allow unrolling, no hardware loop state. No calls.
 */
    .text
    .balign 16
    .global float_pack
    .type float_pack, @function
float_pack:
    /* a0: 576 u16, a1: 576 u8, a2: address of 255 (u16) */
    esp.vldbc.16.ip q2,a2,0
    .rept 36
    esp.vld.128.ip q0,a0,16
    esp.vld.128.ip q1,a0,16
    esp.vmin.u16 q0,q0,q2
    esp.vmin.u16 q1,q1,q2
    esp.vunzip.8 q0,q1
    esp.vst.128.ip q0,a1,16
    .endr
    ret
    .size float_pack,.-float_pack

    .balign 16
    .global float_wet
    .type float_wet, @function
float_wet:
    /* a0,a1: input columns, a2: output, all 128 B (120 visible).
     * a3: 0xfefe.., 0x7f7f.. . Remove low bits before shifting for
     * rounding independence. Clear sign extension and byte bleed too.
     */
    esp.movx.r.sar a4
    li a5,1
    esp.movx.w.sar a5
    esp.vldbc.32.ip q4,a3,4
    esp.vldbc.32.ip q5,a3,0
    .rept 8
    esp.vld.128.ip q0,a0,16
    esp.vld.128.ip q1,a1,16
    .rept 2
    esp.xorq q2,q0,q1
    esp.andq q3,q0,q1
    esp.andq q2,q2,q4
    esp.vsr.u32 q2,q2
    esp.andq q2,q2,q5
    esp.vadd.u32 q1,q2,q3
    .endr
    esp.vst.128.ip q1,a2,16
    .endr
    esp.movx.w.sar a4
    ret
    .size float_wet,.-float_wet
