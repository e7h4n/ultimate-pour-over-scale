// Portable bring-up adapter. No implicit calibration or fixed mapping to filter/carafe.
#pragma once
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include "f33_pins.h"
typedef struct {
    void (*out)(unsigned pin, bool level);
    bool (*in)(unsigned pin);
    void (*us)(unsigned);
} f33_io;

// Prerequisite: disable internal pulls, ADC digital outputs configured low, both supplies stable.
// C5.3 uses dual CS1237-SO: hold SCLK high >100 us to reset/power-down, then low to wake.
static inline void f33_adc_start(f33_io io) {
    io.out(F33_A1_CK,1); io.out(F33_A2_CK,1); io.us(150);
    io.out(F33_A1_CK,0); io.out(F33_A2_CK,0); io.us(100);
}
// Call on fresh DOUT falling edge in a short uninterrupted section. 25th pulse forces high.
// Reserve pulse 26 for explicit offset calibration. Timestamp each DRDY edge separately.
static inline bool f33_read(f33_io io, unsigned channel, int32_t *out) {
    if (!out || channel>1) return false;
    unsigned ck=channel?F33_A2_CK:F33_A1_CK, dt=channel?F33_A2_RDY:F33_A1_RDY;
    if (io.in(dt)) return false;
    uint32_t r=0;
    for(unsigned k=0;k<25;k++) {
        io.out(ck,1); io.us(1);
        if(k<24) r=(r<<1)|io.in(dt);
        io.out(ck,0); io.us(1);
    }
    if (!io.in(dt) || r==0x7fffff || r==0x800000) return false;
    *out=(int32_t)(r^0x800000)-0x800000;
    return true;
}
// Four-wire bridge faults can look like a valid zero. 'healthy' must also include external diagnostics.
// Caller buffers a 100 ms window, then swaps calibrated axes according to the fixture calibration.
// Negative slopes are legal. Matrix includes mechanical coupling, units centigrams per code.
typedef struct { double zero[2], matrix[2][2]; bool commissioned; } f33_cal;
static inline bool f33_pair(const f33_cal *cal, const double mean[2], const int64_t last[2],
                            int64_t now, int64_t max_skew_us, bool healthy, int32_t cg[2]) {
    if (!healthy || !cal || !cal->commissioned || !mean || !last || !cg || max_skew_us<0) return false;
    for(int i=0;i<2;++i) if (last[i]<0 || last[i]>now || now-last[i]>25000) return false;
    if (fabs((double)(last[0]-last[1]))>max_skew_us) return false;
    double det=cal->matrix[0][0]*cal->matrix[1][1]-cal->matrix[0][1]*cal->matrix[1][0];
    if(!isfinite(det)||det==0) return false;
    int32_t temp[2];
    for(int i=0;i<2;i++) {
        double val=0;
        for(int j=0;j<2;j++)val+=(mean[j]-cal->zero[j])*cal->matrix[i][j];
        if (!isfinite(val) || fabs(val)>INT32_MAX-1) return false;
        temp[i]=(int32_t)llround(val);
    }
    cg[0]=temp[0];cg[1]=temp[1];return true;
}
// ADS1115 ratio, same gain on A0 and A1. Limits include an open/short guard.
static inline double f33_ntc(int a0,int a1,double r25,double beta) {
    if (a1<22000 || a1>=30000 || a0<30 || a0>=a1-30 || !(r25>0) || !(beta>0)) return NAN;
    double r=10000.0*a0/(a1-a0);
    return 1.0/(1.0/298.15+log(r/r25)/beta)-273.15;
}
