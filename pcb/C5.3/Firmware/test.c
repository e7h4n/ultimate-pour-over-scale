#include <assert.h>
#include <stdio.h>
#include "scale_port.h"
#include "gate_extract.h"
static unsigned n,t,data,idx,unit;
static bool ready,stuck;
static void write_pin(unsigned pin,bool v){
    if (pin==F33_A_PD) {assert(v==(idx%2));idx++;return;}
    if(v) {assert(pin==(unit?F33_A2_CK:F33_A1_CK));++n;}
}
static void delay(unsigned us){t+=us;}
static bool read_pin(unsigned pin){
    assert(pin==(unit?F33_A2_RDY:F33_A1_RDY));
    if(!n)return !ready;
    if(n==25)return !stuck;
    assert(n<25);return (data>>(24-n))&1;
}
int main(void) {
    f33_io io={write_pin,read_pin,delay};
    f33_adc_start(io);assert(idx==4 && !n && t==300);
    for (unit=0;unit<2;unit++) {
        int32_t v=0; ready=false;
        assert(!f33_read(io,unit,&v)&&!n);
        ready=true;
        for(uint32_t k=0;k<65536;k++) {
            n=t=0; data=(k*253U)&0xffffff;
            bool ok=f33_read(io,unit,&v);
            assert(n==25 && t==50);
            assert(ok==(data!=0x800000 && data!=0x7fffff));
            if(ok)assert(v==((data>0x7fffff)?(int32_t)data-16777216:(int32_t)data));
        }
        n=0;data=0x800000;assert(!f33_read(io,unit,&v));
        n=0;data=0x7fffff;assert(!f33_read(io,unit,&v));
        n=0;data=0xffffff;assert(f33_read(io,unit,&v)&&v==-1);
        n=0;stuck=true;assert(!f33_read(io,unit,&v));stuck=false;n=0;
    }
    puts("ADS1232: 131072 frames, startup toggles, not-ready, clipping, stuck low and sign verified.");
    f33_cal c={{100,-200},{{0,2},{-1,0}},false};
    double m[]={80,-100};int64_t us[]={90000,94000};int32_t w[2];
    assert(!f33_pair(&c,m,us,100000,6250,true,w));c.commissioned=true;
    assert(f33_pair(&c,m,us,100000,6250,true,w)&&w[0]==200&&w[1]==20);
    assert(!f33_pair(&c,m,us,100000,6250,false,w));
    assert(!f33_pair(&c,m,us,100000,3000,true,w));
    assert(!f33_pair(&c,m,us,130000,6250,true,w));
    assert(!f33_pair(&c,m,us,93000,6250,true,w));
    assert(isnan(f33_ntc(0,26400,10000,3950)));
    assert(isnan(f33_ntc(26400,26400,10000,3950)));
    assert(fabs(f33_ntc(13200,26400,10000,3950)-25)<.00001);
    puts("Pair: calibration order, no calibration, validity, skew, stale, future. NTC: 25C, open and short.");
    for(unsigned k=0;k<256;k++) for(unsigned dm=0;dm<256;dm++)for(unsigned f=0;f<=5;f++)
       assert(f33_ready(k,dm,f)==(k==152 && dm==11 && f>3));
    puts("Panel: 393216 mode, C2 and TE combinations passed. No hardware involved.");
}
