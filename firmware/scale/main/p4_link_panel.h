/* SPDX-License-Identifier: Apache-2.0
 * P4 Link R1: Visionox G1323TC101FF-002 (4.01" 192 x 960 AMOLED, RM69330, MIPI-DSI 1 lane, video mode)
 * on the Float 35 A5 main board. */
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "esp_err.h"
#include "../../../pcb/A5-R4E/Firmware/f33_pins.h"
#include "esp_lcd_types.h"

#ifdef __cplusplus
extern "C" {
#endif

#define P4_LINK_H_RES 192 /* visible */
#define P4_LINK_V_RES 960
#define P4_LINK_BYTES_PER_PIXEL 3 /* frame buffer: 24-bit, byte order in memory B, G, R */
/* The vendor's column window is 24 ... 215 (CASET 0x18 ... 0xD7): the driver IC has more column outputs than this
 * glass has columns. With lines of 192 pixels the picture sat about 24 columns off on the glass, with a repeated
 * strip on the other side. So every line is sent 240 pixels wide and the visible picture starts 24 pixels in.
 * (Seen on the board on 2026-12-29: the picture fills the glass, no shift, no repeated strip.) */
#define P4_LINK_LINE_PIXELS 240
#define P4_LINK_X0 24
/* address of the visible pixel (x, y) in a frame buffer */
#define P4_LINK_PIXEL(fb, x, y) \
    ((fb) + ((size_t)(y) * P4_LINK_LINE_PIXELS + P4_LINK_X0 + (size_t)(x)) * P4_LINK_BYTES_PER_PIXEL)

/* Link speed and blanking of the video stream. The refresh rate is
 * 240 MHz / clk_div / ((P4_LINK_LINE_PIXELS + hsw + hbp + hfp) * (P4_LINK_V_RES + vsw + vbp + vfp)). */
typedef struct {
    uint16_t lane_mbps;     /* bit rate of the one data lane; the RM69330 data sheet allows up to 500 */
    uint8_t clk_div;        /* pixel clock = 240 MHz / clk_div */
    uint8_t hsw, hbp, hfp;  /* horizontal sync width, back porch, front porch in pixel clocks */
    uint8_t vsw, vbp, vfp;  /* vertical sync width, back porch, front porch in lines */
    uint8_t hs2lp, lp2hs;   /* what the P4's DSI output reckons for the data lane to go from high-speed to low-power
                               mode and back, in lane byte clocks (8 bit times each); 0 = esp_lcd's 50 and 104 */
} p4_link_timing_t;
/* 60.3 frames per second with the lane at 500 Mbit/s (the limit in the RM69330 data sheet).
 * The vendor's blanking (4.01code.txt) is 11 + 20 + 40 pixel clocks per line. Here 12 pixel clocks are moved from
 * the back porch to the front porch: the line is as long as before, but the gap after a line's picture data is now
 * long enough for the P4's DSI output to take the data lane to low-power mode and back before the next line.
 * Measured on the board on 2026-12-29 with p4_link_panel_lane_watch():
 *  - vendor's blanking at 46 Hz (400 Mbit/s) and 52 Hz (500 Mbit/s): the lane returns after every line;
 *  - vendor's blanking at 60, 65 and 71 Hz: the lane stays in high-speed mode for the whole picture - at 60 Hz for
 *    16.17 ms, whether the lane runs at 450, 480 or 500 Mbit/s;
 *  - this timing: the lane returns after every line (2381 times in 40 ms).
 * Seen on the board: with the vendor's blanking at 60 Hz (450 Mbit/s) about ten lines at the end of the picture
 * came out white, as if the panel stopped listening after 16.0 ms (950 lines) of high-speed mode in one piece. That
 * reading is not proven, and this timing has not been looked at on the glass yet.
 * Other rates, seen on the board with the test card for five seconds each: clean at 46, 52, 60, 65 and 71 Hz; at
 * 78 Hz (600 Mbit/s) the picture breaks up, above that it is noise, from 1200 Mbit/s on the panel does not scan. */
#define P4_LINK_TIMING_DEFAULT {500, 13, 11, 8, 52, 4, 10, 10, 0, 0}
/* The timing of the first builds: the vendor's blanking and line period, 46.1 frames per second. */
#define P4_LINK_TIMING_46HZ {400, 17, 11, 20, 40, 4, 10, 10, 0, 0}

/* Float 35 A5 display J1. J3 carries battery power only. */
#define P4_LINK_PIN_CTRL F33_CTRL /* CTRL via U7: TPS65631W enable + ELVSS programming */
#define P4_LINK_PIN_RST F33_RST_IN  /* RST_IN: panel reset, active low */
#define P4_LINK_PIN_TE F33_TE  /* J1.24 TE: one pulse per frame once the panel is on */

/** Bring the panel up in the order this module needs:
 *  reset -> init -> Sleep Out -> video stream -> Display On -> only then the ELVDD/ELVSS converter.
 *  (With the converter enabled before Sleep Out the RM69330 never starts scanning.)
 *  @param[out] panel   DPI panel handle (esp_lcd), valid until p4_link_panel_stop()
 *  @param[out] fb      frame buffer, P4_LINK_LINE_PIXELS * P4_LINK_V_RES * P4_LINK_BYTES_PER_PIXEL bytes;
 *                      use P4_LINK_PIXEL() - only the columns P4_LINK_X0 ... P4_LINK_X0 + 191 are visible */
esp_err_t p4_link_panel_start(esp_lcd_panel_handle_t *panel, uint8_t **fb);
/** The same with another link speed / blanking (refresh-rate experiments, see rate_sweep.c). */
esp_err_t p4_link_panel_start_timing(const p4_link_timing_t *timing, esp_lcd_panel_handle_t *panel, uint8_t **fb);

/** Push the lines [y0, y1) of the frame buffer to the panel (cache write-back; the stream itself is continuous). */
esp_err_t p4_link_panel_flush(int y0, int y1);

/** Two frame buffers take turns (no tearing): draw a complete picture into the back buffer, then present it.
 *  p4_link_panel_present() returns after the switch, i.e. when the other buffer may be drawn into. */
uint8_t *p4_link_panel_back_buffer(void);
esp_err_t p4_link_panel_present(void);
/** Wait for the end of the frame currently sent to the panel (every 16.6 ms with the default timing). */
bool p4_link_panel_wait_frame(uint32_t ms);
/** Length of one panel frame in nanoseconds with the timing in use (16576300 by default); 0 when stopped. */
uint32_t p4_link_panel_frame_ns(void);
/** 0..255, DCS 51h. */
esp_err_t p4_link_panel_set_brightness(uint8_t level);

/** Ordered power-down: converter off -> Display Off -> Sleep In -> stream off -> reset low. */
esp_err_t p4_link_panel_stop(void);

/** What the panel itself says about the link since its reset. */
typedef struct {
    bool answered;   /* the panel answered all three reads */
    uint8_t errors;  /* DCS 05h: errors the panel counted on DSI, bit 7 = more than 127 */
    uint8_t signal;  /* DCS 0Eh: bit 7 = TE on, bit 0 = error on DSI */
    uint8_t power;   /* DCS 0Ah: 9Ch = sleep out, display on, booster running */
    uint32_t ack;    /* error bits of the panel's acknowledge-and-error reports (DSI host INT_ST0, bits 0-15):
                        bit 8 = header error corrected, bit 9 = header error not correctable, bit 10 = checksum
                        error in a long packet (picture data) */
    uint32_t ack_before; /* the same register before these reads (left from the start-up reads) */
    uint32_t host;   /* the P4's own DSI error flags (INT_ST1) */
} p4_link_report_t;
/** Ask the panel. This switches the OLED supply off and ENDS the video stream (the reads need command mode),
 *  so only p4_link_panel_stop() may follow. Used by the refresh-rate experiment (rate_sweep.c). */
esp_err_t p4_link_panel_link_report(p4_link_report_t *report);

/** TE pulses seen since start (GPIO interrupt counter). As many per second as frames are sent (60.3) while the
 *  panel follows the stream. */
uint32_t p4_link_panel_te_count(void);
/** Frames the P4 has sent since start (counted at the end of every frame). */
uint32_t p4_link_panel_frame_count(void);
/** The latest TE pulse: how long it was high, and how long after the P4 had handed the end of a frame to its DSI
 *  output it began (both in microseconds, a few microseconds of interrupt latency included). Tells where the
 *  panel's own frame sits relative to the stream. */
void p4_link_panel_te_timing(uint32_t *high_us, uint32_t *after_frame_us);
/** Watch the data lane for `ms` milliseconds (the caller is busy for that long): how often it came back to the
 *  low-power stop state, and the longest stretch it stayed in high-speed mode without doing so, in microseconds.
 *  With the default timing the lane comes back after every line (about 60 times per millisecond, longest stretch
 *  one line = 17 us, or two when the watching misses a return). A timing that keeps the lane in high-speed mode for
 *  the whole picture gives about 2 returns per millisecond and a longest stretch of 960 lines. */
void p4_link_panel_lane_watch(uint32_t ms, uint32_t *lp_returns, uint32_t *longest_hs_us);
/** Error flags of the P4's own DSI output collected since start (INT_ST1; bit 19 = the picture data did not arrive
 *  in time for a line). 0 in normal operation. */
uint32_t p4_link_panel_host_flags(void);

#ifdef __cplusplus
}
#endif
