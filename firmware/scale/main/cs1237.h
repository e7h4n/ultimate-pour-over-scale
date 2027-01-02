/* SPDX-License-Identifier: Apache-2.0
 * CS1237 24-bit Sigma-Delta ADC portable bit-bang protocol (U13=J4, U14=J5 on Float C5.3).
 *
 * Config register layout (8 bits):
 *   bit 7   : reserved (0)
 *   bit 6   : REFO_OFF  (1 = internal REFOUT off; C5.3 feeds external ratiometric REFIN = AV3)
 *   bits 5:4: SPEED     (00=10 Hz, 01=40 Hz, 10=640 Hz, 11=1280 Hz)
 *   bits 3:2: PGA       (00=1, 01=2, 10=64, 11=128)
 *   bits 1:0: CH        (00=Ch A bridge, 10=internal temp sensor, 11=internal short)
 *
 * Power-down: hold SCLK HIGH >= 100 us (consumes < 1 uA).
 * Wake-up:    drive SCLK LOW; first valid conversion follows 3-4 cycles.
 */
#pragma once
#include <stdbool.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define CS1237_REFO_OFF     (1u << 6)
#define CS1237_SPEED_10HZ   (0u << 4)
#define CS1237_SPEED_40HZ   (1u << 4)
#define CS1237_SPEED_640HZ  (2u << 4)
#define CS1237_SPEED_1280HZ (3u << 4)
#define CS1237_PGA_1        (0u << 2)
#define CS1237_PGA_2        (1u << 2)
#define CS1237_PGA_64       (2u << 2)
#define CS1237_PGA_128      (3u << 2)
#define CS1237_CH_A         (0u << 0)
#define CS1237_CH_TEMP      (2u << 0)
#define CS1237_CH_SHORT     (3u << 0)

/* Default C5.3 bridge config: external ratiometric REFIN (REFO_OFF=1), 40 Hz, PGA 128, Ch A. */
#define CS1237_CFG_C53_BRIDGE (CS1237_REFO_OFF | CS1237_SPEED_40HZ | CS1237_PGA_128 | CS1237_CH_A)
/* On-chip die temperature diagnostic config: 40 Hz, PGA 1, Temp channel. */
#define CS1237_CFG_C53_TEMP   (CS1237_REFO_OFF | CS1237_SPEED_40HZ | CS1237_PGA_1 | CS1237_CH_TEMP)

#define CS1237_CMD_WRITE_CFG 0x65u
#define CS1237_CMD_READ_CFG  0x56u

typedef struct {
    void (*sclk_out)(unsigned pin, bool level);
    void (*dout_dir)(unsigned pin, bool output);
    void (*dout_out)(unsigned pin, bool level);
    bool (*dout_in)(unsigned pin);
    void (*delay_us)(unsigned us);
} cs1237_io_t;

static inline void cs1237_pulse(const cs1237_io_t *io, unsigned ck)
{
    io->sclk_out(ck, true);
    io->delay_us(1);
    io->sclk_out(ck, false);
    io->delay_us(1);
}

static inline void cs1237_power_down(const cs1237_io_t *io, unsigned ck)
{
    io->sclk_out(ck, true);
    io->delay_us(150); /* >= 100 us puts CS1237 into < 1 uA power-down */
}

static inline void cs1237_wake(const cs1237_io_t *io, unsigned ck, unsigned dt)
{
    io->dout_dir(dt, false);
    io->sclk_out(ck, false);
    io->delay_us(20);
}

/* Read one 24-bit signed conversion (clocks 1..27). Caller must invoke when DRDY is LOW.
 * Clock 27 forces DRDY/DOUT high so a subsequent low-level interrupt only fires on the next sample. */
static inline bool cs1237_read_raw(const cs1237_io_t *io, unsigned ck, unsigned dt, int32_t *out)
{
    if (!io || !out) return false;
    if (io->dout_in(dt)) return false;

    uint32_t raw = 0;
    for (unsigned k = 0; k < 24; k++) {
        io->sclk_out(ck, true);
        io->delay_us(1);
        raw = (raw << 1) | (io->dout_in(dt) ? 1u : 0u);
        io->sclk_out(ck, false);
        io->delay_us(1);
    }
    /* Clocks 25..27: status bits + force DOUT high */
    for (unsigned k = 0; k < 3; k++) {
        cs1237_pulse(io, ck);
    }
    if (!io->dout_in(dt) || raw == 0x7fffffu || raw == 0x800000u) return false;
    *out = (int32_t)(raw ^ 0x800000u) - 0x800000;
    return true;
}

/* Write CS1237 8-bit config register (46-clock sequence). Must be called when DRDY is LOW. */
static inline bool cs1237_write_config(const cs1237_io_t *io, unsigned ck, unsigned dt, uint8_t cfg)
{
    if (!io || io->dout_in(dt)) return false;
    /* Clocks 1..27: discard data + status + DRDY high */
    for (unsigned k = 0; k < 27; k++) cs1237_pulse(io, ck);
    /* Clocks 28..29: chip switches DOUT to input */
    cs1237_pulse(io, ck);
    cs1237_pulse(io, ck);
    /* Clocks 30..36: 7-bit write command 0x65 MSB first */
    io->dout_dir(dt, true);
    for (int bit = 6; bit >= 0; bit--) {
        io->dout_out(dt, ((CS1237_CMD_WRITE_CFG >> bit) & 1u) != 0);
        cs1237_pulse(io, ck);
    }
    /* Clock 37: switch direction ack cycle */
    cs1237_pulse(io, ck);
    /* Clocks 38..45: 8-bit config byte MSB first */
    for (int bit = 7; bit >= 0; bit--) {
        io->dout_out(dt, ((cfg >> bit) & 1u) != 0);
        cs1237_pulse(io, ck);
    }
    /* Clock 46: release DOUT back to input */
    io->dout_dir(dt, false);
    cs1237_pulse(io, ck);
    return true;
}

/* Read CS1237 8-bit config register (46-clock sequence). Must be called when DRDY is LOW. */
static inline bool cs1237_read_config(const cs1237_io_t *io, unsigned ck, unsigned dt, uint8_t *cfg_out)
{
    if (!io || !cfg_out || io->dout_in(dt)) return false;
    for (unsigned k = 0; k < 27; k++) cs1237_pulse(io, ck);
    cs1237_pulse(io, ck);
    cs1237_pulse(io, ck);
    io->dout_dir(dt, true);
    for (int bit = 6; bit >= 0; bit--) {
        io->dout_out(dt, ((CS1237_CMD_READ_CFG >> bit) & 1u) != 0);
        cs1237_pulse(io, ck);
    }
    /* Clock 37: release DOUT so CS1237 drives config bits */
    io->dout_dir(dt, false);
    cs1237_pulse(io, ck);
    uint8_t val = 0;
    for (unsigned k = 0; k < 8; k++) {
        io->sclk_out(ck, true);
        io->delay_us(1);
        val = (uint8_t)((val << 1) | (io->dout_in(dt) ? 1u : 0u));
        io->sclk_out(ck, false);
        io->delay_us(1);
    }
    /* Clock 46: force DOUT high */
    cs1237_pulse(io, ck);
    *cfg_out = val;
    return true;
}

#ifdef __cplusplus
}
#endif
