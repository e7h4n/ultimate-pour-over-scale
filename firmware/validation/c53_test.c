/* SPDX-License-Identifier: Apache-2.0
 * Host unit & integration test suite for Float 35 C5.3 firmware:
 *   1. CS1237 46-clock config write/read, 24-bit signed decode, saturation guard, power-down
 *   2. Battery SOC curve, TC4056A status decode, pulsed NTC Beta calculation & open/short guard
 *   3. Integrated 40 Hz bridge.c + cw/duo.c + flow.c + scale.c v3 pour-over scenarios
 */
#include "bridge.h"
#include "c53_power_sense.h"
#include "cs1237.h"
#include "flow.h"
#include "scale.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

/* ---------------- 1. Mock CS1237 Chip State Machine ---------------- */
typedef struct {
    int32_t sample;
    uint8_t cfg;
    bool sclk;
    bool dout_is_out;
    bool host_dout;
    int clk_cnt;
    uint8_t cmd_bits;
    uint8_t wr_bits;
    bool reading_cfg;
    bool writing_cfg;
    unsigned sclk_high_us;
    bool powered_down;
} mock_cs1237_t;

static mock_cs1237_t g_cs;

static void m_sclk(unsigned pin, bool lvl)
{
    (void)pin;
    if (lvl && !g_cs.sclk) {
        /* Rising edge */
        g_cs.clk_cnt++;
        if (g_cs.clk_cnt >= 30 && g_cs.clk_cnt <= 36) {
            g_cs.cmd_bits = (uint8_t)((g_cs.cmd_bits << 1) | (g_cs.host_dout ? 1u : 0u));
            if (g_cs.clk_cnt == 36) {
                uint8_t cmd7 = g_cs.cmd_bits & 0x7fu;
                g_cs.writing_cfg = (cmd7 == CS1237_CMD_WRITE_CFG);
                g_cs.reading_cfg = (cmd7 == CS1237_CMD_READ_CFG);
                g_cs.wr_bits = 0;
            }
        } else if (g_cs.clk_cnt >= 38 && g_cs.clk_cnt <= 45 && g_cs.writing_cfg) {
            g_cs.wr_bits = (uint8_t)((g_cs.wr_bits << 1) | (g_cs.host_dout ? 1u : 0u));
            if (g_cs.clk_cnt == 45) g_cs.cfg = g_cs.wr_bits;
        }
    } else if (!lvl && g_cs.sclk) {
        g_cs.sclk_high_us = 0;
        g_cs.powered_down = false;
    }
    g_cs.sclk = lvl;
}
static void m_dout_dir(unsigned pin, bool out) { (void)pin; g_cs.dout_is_out = out; }
static void m_dout_out(unsigned pin, bool lvl) { (void)pin; g_cs.host_dout = lvl; }
static bool m_dout_in(unsigned pin)
{
    (void)pin;
    if (g_cs.clk_cnt == 0) return false; /* DRDY low before read */
    if (g_cs.clk_cnt >= 1 && g_cs.clk_cnt <= 24) {
        uint32_t u = (uint32_t)(g_cs.sample & 0xffffff);
        return ((u >> (24 - g_cs.clk_cnt)) & 1u) != 0;
    }
    if (g_cs.clk_cnt >= 38 && g_cs.clk_cnt <= 45 && g_cs.reading_cfg) {
        return ((g_cs.cfg >> (45 - g_cs.clk_cnt)) & 1u) != 0;
    }
    return true; /* clock 27+ forces DOUT high */
}
static void m_delay(unsigned us)
{
    if (g_cs.sclk) {
        g_cs.sclk_high_us += us;
        if (g_cs.sclk_high_us >= 100) g_cs.powered_down = true;
    }
}

static void test_cs1237(void)
{
    const cs1237_io_t io = {m_sclk, m_dout_dir, m_dout_out, m_dout_in, m_delay};

    /* Config write -> read-back verify */
    memset(&g_cs, 0, sizeof(g_cs));
    g_cs.cfg = 0x0C; /* datasheet reset default: 10 Hz PGA 128 REFO_ON */
    assert(cs1237_write_config(&io, 1, 39, CS1237_CFG_C53_BRIDGE));
    assert(g_cs.cfg == CS1237_CFG_C53_BRIDGE);
    assert(!g_cs.dout_is_out);

    g_cs.clk_cnt = 0;
    uint8_t rd = 0;
    assert(cs1237_read_config(&io, 1, 39, &rd));
    assert(rd == CS1237_CFG_C53_BRIDGE);

    /* Signed 24-bit positive, negative, and rail-saturation rejection */
    int32_t code = 0;
    g_cs.clk_cnt = 0; g_cs.sample = 123456;
    assert(cs1237_read_raw(&io, 1, 39, &code) && code == 123456);

    g_cs.clk_cnt = 0; g_cs.sample = -54321;
    assert(cs1237_read_raw(&io, 1, 39, &code) && code == -54321);

    g_cs.clk_cnt = 0; g_cs.sample = 0x7fffff;
    assert(!cs1237_read_raw(&io, 1, 39, &code));

    g_cs.clk_cnt = 0; g_cs.sample = (int32_t)0xff800000;
    assert(!cs1237_read_raw(&io, 1, 39, &code));

    /* Power-down (>100 us SCLK high) & wake */
    cs1237_power_down(&io, 1);
    assert(g_cs.powered_down);
    cs1237_wake(&io, 1, 39);
    assert(!g_cs.powered_down);
    printf("PASS: CS1237 protocol (config write/read 0x%02X, 24-bit signed, saturation, power-down)\n", rd);
}

/* ---------------- 2. Battery & NTC Math Tests ---------------- */
static void test_power_sense(void)
{
    assert(c53_mv_to_soc(3200) == 0);
    assert(c53_mv_to_soc(3300) == 0);
    assert(c53_mv_to_soc(3760) == 45);
    assert(c53_mv_to_soc(4180) == 100);
    assert(c53_mv_to_soc(4300) == 100);
    for (int mv = 3300; mv < 4200; mv += 25) {
        assert(c53_mv_to_soc(mv) <= c53_mv_to_soc(mv + 25));
    }

    assert(c53_decode_charger(true, true) == C53_CHG_BATTERY);
    assert(c53_decode_charger(true, false) == C53_CHG_CHARGING);
    assert(c53_decode_charger(false, true) == C53_CHG_FULL);
    assert(c53_decode_charger(false, false) == C53_CHG_FAULT);

    int32_t ohms = 0;
    float tc = 0.0f;
    /* 10k / (10k + 10k) * 3330 mV = 1665 mV -> exactly 25.0 C */
    assert(c53_ntc_calc(1665, 3330, &ohms, &tc));
    assert(ohms >= 9990 && ohms <= 10010);
    assert(fabsf(tc - 25.0f) < 0.05f);

    /* Open & short guards */
    assert(!c53_ntc_calc(3310, 3330, &ohms, &tc) && ohms == -1);
    assert(!c53_ntc_calc(20, 3330, &ohms, &tc) && ohms == -1);
    printf("PASS: Battery SOC, TC4056A decode, NTC Beta (25.0 C @ 10k) & fault guards\n");
}

/* ---------------- 3. Integrated v3 Firmware Scenario Tests ---------------- */
static void step10hz(scale_t *s, int64_t *us, float dur_s, float a_g, float b_g)
{
    int n = (int)lroundf(dur_s * 10.0f);
    for (int i = 0; i < n; i++) {
        *us += 100000LL;
        scale_sample(s, *us, (int32_t)lroundf(a_g * 100.0f), (int32_t)lroundf(b_g * 100.0f));
        fx_input_t in;
        scale_frame(s, *us, *us * 1e-6f, 0.1f, 0, &in);
    }
}

static bool has_evt(const scale_t *s, cw_brew_evt_type_t t)
{
    for (unsigned i = 0; i < s->duo.event_count; i++)
        if (s->duo.events[i].type == t) return true;
    return false;
}

static void test_integrated_v3(void)
{
    scale_t s;
    int64_t us = 1000000LL;

    /* 3a: Lower-scale 4s slow bean dosing MUST NOT start brew + FLOW_DOSE_TAP locks 15.0g */
    scale_init(&s, 0, 1);
    step10hz(&s, &us, 1.5f, 0.0f, 42.0f);
    flow_event(&s.f, FLOW_RIGHT, 0); /* tare dosing cup */
    for (int i = 1; i <= 40; i++) {
        us += 100000LL;
        scale_sample(&s, us, 0, (int32_t)lroundf((42.0f + 15.0f * i / 40.0f) * 100.0f));
        fx_input_t in; scale_frame(&s, us, us * 1e-6f, 0.1f, 0, &in);
    }
    assert(s.f.state == FLOW_IDLE);
    assert(flow_event(&s.f, FLOW_DOSE_TAP, 0));
    assert(fabsf(s.f.dose - 15.0f) < 0.2f);

    /* 3b: Upper-scale 1.2s grounds dump (15g) MUST NOT start brew */
    step10hz(&s, &us, 2.0f, 280.0f, 310.0f);
    for (int i = 1; i <= 12; i++) {
        us += 100000LL;
        scale_sample(&s, us, (int32_t)lroundf((280.0f + 15.0f * i / 12.0f) * 100.0f), 31000);
        fx_input_t in; scale_frame(&s, us, us * 1e-6f, 0.1f, 0, &in);
    }
    step10hz(&s, &us, 3.0f, 295.0f, 310.0f);
    assert(s.f.state == FLOW_IDLE);

    /* 3c: Sustained 3.5s pour on A -> BREW, then 4s swirl lift -> SWIRL resume,
     *     then 9s lift -> FLOW_DONE -> put back -> HOT_RESUME! */
    for (int i = 1; i <= 100; i++) {
        us += 100000LL;
        float lt = i * 0.1f;
        float add = 5.0f * lt;
        float out = lt > 3.0f ? (lt - 3.0f) * 1.0f : 0.0f;
        scale_sample(&s, us, (int32_t)lroundf((295.0f + add - out) * 100.0f),
                     (int32_t)lroundf((310.0f + out) * 100.0f));
        fx_input_t in; scale_frame(&s, us, us * 1e-6f, 0.1f, 0, &in);
    }
    assert(s.f.state == FLOW_BREW);
    step10hz(&s, &us, 4.0f, 338.0f, 317.0f); /* settle */
    step10hz(&s, &us, 4.0f, 0.0f, 317.0f);   /* 4s swirl lift -> LIFT_HOLD */
    assert(s.duo.phase == CW_DUO_LIFT_HOLD);
    step10hz(&s, &us, 2.0f, 338.0f, 317.0f); /* put back -> SWIRL resume */
    assert(s.f.state == FLOW_BREW && has_evt(&s, CW_EVT_SWIRL));

    /* Long 8s lift -> FLOW_DONE (hot_resume_armed), then return dripper -> FLOW_BREW! */
    step10hz(&s, &us, 8.0f, 0.0f, 317.0f);
    assert(s.f.state == FLOW_DONE && s.duo.hot_resume_armed);
    step10hz(&s, &us, 2.0f, 338.0f, 317.0f);
    assert(s.f.state == FLOW_BREW && has_evt(&s, CW_EVT_HOT_RESUME));

    /* 3d: Two-stage Switch immersion (B flat at 10g for 12s) + stir + +230g valve spike -> VALVE, 0 false end! */
    scale_init(&s, 150, 2);
    us = 1000000LL;
    step10hz(&s, &us, 2.0f, 280.0f, 310.0f);
    /* Pour 200g with 10g open-bloom out, then flat B=10g steep for 15s */
    for (int i = 1; i <= 150; i++) {
        us += 100000LL;
        float lt = i * 0.1f;
        float w = lt < 15.0f ? 200.0f * (lt / 15.0f) : 200.0f;
        float o = lt < 4.0f ? 10.0f * (lt / 4.0f) : 10.0f;
        scale_sample(&s, us, (int32_t)lroundf((280.0f + w - o) * 100.0f),
                     (int32_t)lroundf((310.0f + o) * 100.0f));
        fx_input_t in; scale_frame(&s, us, us * 1e-6f, 0.1f, 0, &in);
    }
    assert(s.f.state == FLOW_BREW);
    step10hz(&s, &us, 12.0f, 470.0f, 320.0f); /* 12s flat B=10g steep */
    /* 4s stir oscillation +-35g */
    for (int i = 1; i <= 40; i++) {
        us += 100000LL;
        float osc = 35.0f * sinf(6.283185f * (i * 0.1f) * 1.1f);
        scale_sample(&s, us, (int32_t)lroundf((470.0f + osc) * 100.0f), 32000);
        fx_input_t in; scale_frame(&s, us, us * 1e-6f, 0.1f, 0, &in);
    }
    step10hz(&s, &us, 5.0f, 470.0f, 320.0f);
    assert(has_evt(&s, CW_EVT_STIR) && !has_evt(&s, CW_EVT_VALVE));
    /* +230g 0.7s valve press + rapid outflow */
    for (int i = 1; i <= 7; i++) {
        us += 100000LL;
        float spk = 230.0f * sinf(3.14159f * i / 7.0f);
        scale_sample(&s, us, (int32_t)lroundf((470.0f + spk) * 100.0f), 32000);
        fx_input_t in; scale_frame(&s, us, us * 1e-6f, 0.1f, 0, &in);
    }
    for (int i = 1; i <= 120; i++) {
        us += 100000LL;
        float dr = 12.0f * (i * 0.1f);
        if (dr > 160.0f) dr = 160.0f;
        scale_sample(&s, us, (int32_t)lroundf((470.0f - dr) * 100.0f),
                     (int32_t)lroundf((320.0f + dr) * 100.0f));
        fx_input_t in; scale_frame(&s, us, us * 1e-6f, 0.1f, 0, &in);
    }
    assert(s.f.state == FLOW_BREW);
    assert(has_evt(&s, CW_EVT_VALVE));
    assert(fabsf(s.water / 100.0f - 200.0f) < 3.0f);

    /* 3e: Water-first TOP-DOSE (+15g in 0.8s) -> subtracted from net water */
    scale_init(&s, 150, 3);
    us = 1000000LL;
    step10hz(&s, &us, 2.0f, 280.0f, 310.0f);
    for (int i = 1; i <= 150; i++) {
        us += 100000LL;
        scale_sample(&s, us, (int32_t)lroundf((280.0f + 200.0f * i / 150.0f) * 100.0f), 31000);
        fx_input_t in; scale_frame(&s, us, us * 1e-6f, 0.1f, 0, &in);
    }
    step10hz(&s, &us, 5.0f, 480.0f, 310.0f);
    for (int i = 1; i <= 8; i++) {
        us += 100000LL;
        scale_sample(&s, us, (int32_t)lroundf((480.0f + 15.0f * i / 8.0f) * 100.0f), 31000);
        fx_input_t in; scale_frame(&s, us, us * 1e-6f, 0.1f, 0, &in);
    }
    step10hz(&s, &us, 4.0f, 495.0f, 310.0f);
    assert(has_evt(&s, CW_EVT_TOP_DOSE));
    assert(fabsf(s.water / 100.0f - 200.0f) < 2.0f);

    printf("PASS: Integrated v3 firmware (dosing/tap-lock, swirl, hot-resume, two-stage Switch valve, stir, top-dose)\n");
}

int main(void)
{
    test_cs1237();
    test_power_sense();
    test_integrated_v3();
    printf("ALL C5.3 HOST TESTS PASSED!\n");
    return 0;
}
