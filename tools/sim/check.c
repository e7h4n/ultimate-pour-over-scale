// SPDX-License-Identifier: Apache-2.0
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "scale.h"
#include "dose.h"
#define OK(expr,what) do { if (!(expr)) {fprintf(stderr,"FAIL %d %s\n",__LINE__,what);exit(1);} puts("PASS  " what); } while(0)

static scale_t s;
static fx_input_t in;
static int64_t now;
static int w, b;
static void frame(int press)
{
    now+=100000;
    scale_sample(&s,now,40000+w-b,40000+b,false,true);
    scale_frame(&s,now,(float)now/1e6f,0.1f,press,&in);
}
static void wait_n(int n) { while (n-->0) frame(0); }
static void tap(int k) { frame(k); frame(0); }
static void hold(int k,int n) { while(n-->0) frame(k); frame(0); }
static void setup(void)
{
    now=0; w=b=0;
    scale_init(&s,150,42);
    wait_n(40);
    tap(2);
}
static void dose(int dg)
{
    w=dg*10;
    wait_n(6);
    tap(2);
}
static void check_dose(void)
{
    setup();
    OK(in.weight==0 && s.f.saved_dg==150 && !s.f.pending_dg,"container tare does not arm storage");
    dose(182);
    OK(in.weight==0 && s.f.dose==18.2f && s.f.pending_dg==182 && !s.f.save_requested,"18.2 g belongs to this cup after first tap");
    tap(2);
    OK(s.f.save_requested && s.f.writing_dg==182 && !in.dose_feedback && !in.tared,"second tap requests a write, no optimistic green");
    flow_saved(&s.f,181,true);
    OK(!s.f.feedback && s.f.saved_dg==150,"unrelated completion ignored");
    flow_saved(&s.f,182,false); frame(0);
    OK(in.dose_feedback<0 && s.f.saved_dg==150 && s.f.pending_dg==182,"commit error keeps old favorite and deliberate retry available");
    tap(2); flow_saved(&s.f,182,true); frame(0);
    OK(in.dose_feedback==1 && s.f.saved_dg==182 && !s.f.pending_dg,"commit acknowledgement lights check");
    wait_n(16);
    OK(!in.dose_feedback && !s.f.save_requested,"feedback expires");
    hold(2,22);
    OK(s.f.state==FLOW_OFF,"right long off");
    tap(1);
    OK(in.mode==FX_IDLE && s.f.dose==18.2f && !s.f.timer_run,"wake restores preference without another action");
    setup(); dose(150);
    OK(!s.f.pending_dg && !s.f.save_requested,"same stored preference skips write");
    setup(); dose(180); w+=10; frame(0); w-=10; frame(0); tap(2);
    OK(!s.f.save_requested,"moving away from zero cancels confirmation");
    setup(); dose(180); tap(1); tap(1); w+=2000; wait_n(6); tap(2);
    OK(!s.f.save_requested && !s.f.pending_dg && s.f.dose==18 && !in.weight,"paused stopwatch right tap is plain tare");
    setup(); dose(170); tap(2); hold(2,22); flow_saved(&s.f,170,true);
    OK(s.f.state==FLOW_OFF && s.f.saved_dg==170 && !s.f.feedback,"late NVS success updates preference but never paints on another page");
    setup(); dose(185); tap(2); dose_poll(&s.f);
    OK(!s.f.save_requested && s.f.saved_dg==150 && s.f.feedback<0 && !dose_begin(),"RAM image never claims persistence");
    setup(); dose(50);
    OK(s.f.pending_dg==50,"lower dose boundary");
    setup(); dose(400);
    OK(s.f.pending_dg==400,"upper dose boundary");
    setup(); dose(401);
    OK(!s.f.pending_dg && s.f.dose==15,"above 40 g just tares");
    setup(); w=1750; tap(2);
    OK(!s.f.pending_dg,"unstable first tap cannot arm flash");
    setup(); dose(191); now+=400000; scale_frame(&s,now,0,0.1f,0,&in);
    OK(!s.f.pending_dg && !s.f.valid,"stale weight disarms storage");
    setup(); dose(191); w+=100; wait_n(1); tap(2);
    OK(!s.f.save_requested,"nonzero tap is not confirmation");
}
static void pour(void)
{
    setup();
    for (int i=0;i<60;i++) {
        w+=100;
        if (i>=20) b+=50;
        frame(0);
    }
    wait_n(22);
}
static void check_brew(void)
{
    setup();
    for (int i=0;i<5;i++) {w+=100; frame(0);}
    OK(in.mode==FX_IDLE,"0.4 seconds of rise is too short");
    w+=100; frame(0);
    OK(in.mode==FX_BREW && fabsf(in.brew_t-.5f)<.0001 && in.water==6 && in.out==0,"start is backdated to onset and total gain is used");
    OK(in.log_n==3 && in.log_water[0]==10 && in.log_water[1]==35 && in.log_water[2]==60,"pre-roll resampled at 0, 250 and 500 ms in decigrams");
    w=1750; b=90; wait_n(6); tap(2);
    OK(in.mode==FX_IDLE && s.f.pending_dg==175 && !in.weight && in.tared,"early brew under 1 g can be corrected to coffee");
    tap(2);
    OK(s.f.writing_dg==175 && !in.dose_feedback,"second tap after correction requests storage");
    setup();
    for (int i=0;i<10;i++) { w+=100; frame(0); }
    b=100; frame(0); tap(2);
    OK(in.mode==FX_BREW,"right is locked at exactly 1 g out");
    b=0; frame(0); tap(2);
    OK(in.mode==FX_BREW,"weight falling after lock never reopens dose correction");
    hold(1,11);
    OK(in.mode==FX_IDLE,"left hold abandons a brew");
    setup(); tap(1);
    for(int i=0;i<40;i++) {w+=100; frame(0);}
    OK(in.mode==FX_IDLE && in.timer_run,"manual stopwatch inhibits automatic brew");
    setup(); w=40000; wait_n(20);
    OK(in.mode==FX_IDLE,"plate placement is not a pour");
    setup(); for(int i=0;i<14;i++) { b+=40; frame(0); }
    OK(in.mode==FX_IDLE,"server-only gain cannot start a brew");
    pour();
    OK(in.water==60 && in.out==20 && s.f.reading==860 && s.f.out==20,"independent supports summed once, cup gain independent");
    OK(in.log_water[17]==435 && in.log_out[17]==118,"both curves interpolated with half-up rounding");
    OK(!scale_tds(&s,(packet_t){TDS,s.cup,1300,0}),"TDS rejected before finish");
    int n=in.log_n;
    w-=15000; wait_n(8);
    OK(in.mode==FX_BREW && in.out==20 && in.water==60 && in.log_n==n,"brief dripper lift holds clean values");
    wait_n(7);
    OK(in.mode==FX_DONE && in.out==20 && in.water==60 && in.log_n==n,"dripper lift confirmed on settled plateau");
    uint32_t id=scale_waiting(&s);
    float t=in.brew_t;
    w=0; b=0; wait_n(12);
    OK(id && t==in.brew_t && n==in.log_n && in.water==60 && in.out==20,"result and log frozen while unloading");
    OK(!flow_event(&s.f,FLOW_TDS,NAN) && !scale_tds(&s,(packet_t){TDS,id-1,1300,0}) &&
       !scale_tds(&s,(packet_t){TDS,id,0,0}) && !scale_tds(&s,(packet_t){TDS,id,1300,1}),"nonfinite, stale, zero and faulty TDS rejected");
    OK(scale_tds(&s,(packet_t){TDS,id,1300,0}) && !scale_tds(&s,(packet_t){TDS,id,1400,0}),"first valid TDS wins");
    frame(0);
    OK(in.tds==1.3f && !scale_waiting(&s) && fabsf(fx_extraction(&in)-1.733333f)<0.001,"TDS carried as percent");
    hold(1,11);
    OK(s.f.state==FLOW_IDLE && !in.weight && !in.log_n && s.f.dose==15,"next cup is zeroed and uses the stored dose");
    pour(); w-=20000; b-=20000; wait_n(11);
    OK(in.mode==FX_BREW,"short server move does not finish");
    wait_n(4);
    OK(in.mode==FX_DONE && in.out==20 && in.water==60,"server held off for 1.2 s confirms clean result");
    pour(); w-=20000; b-=20000; wait_n(6); w+=20000; b+=20000; wait_n(20);
    OK(in.mode==FX_BREW && in.out==20 && in.water==60,"server returned before timeout continues brew");
    tap(1);
    OK(in.mode==FX_DONE && scale_waiting(&s),"manual finish opens same TDS path");
    pour();
    OK(!scale_sample(&s,now,0,0,true,true) && !s.interrupted,"duplicate sample ignored");
    now+=100000;
    OK(!scale_sample(&s,now,-8388608,0,false,true) && s.interrupted,"saturated ADC is not a lift");
    w-=18000; wait_n(20);
    OK(in.mode==FX_BREW && in.water==60 && in.out==20,"interrupted stream requires deliberate manual finish");
    tap(1);
    OK(in.mode==FX_DONE && in.water==60,"manual finish after interruption");
    pour(); wait_n(1850);
    OK(in.log_n==720 && in.log_water[719]==600 && in.brew_t>190,"log stops at 720 points while clock continues");
    for(int i=0;i<25;i++) {w+=100; frame(0);} wait_n(14); w-=15000; wait_n(16);
    OK(in.mode==FX_DONE && in.water==85 && in.log_water[719]==600,"late finish does not rewrite the 3 minute trace");
    setup();
    for (int i=0;i<20;i++) {
        now+=100000;
        scale_sample(&s,now,80000+i*100,40000+i*20,true,true);
        scale_frame(&s,now,0,.1f,0,&in);
    }
    OK(in.mode==FX_BREW && in.water==19 && in.out==3.8f,"stacked input is never added twice");

    // A UART poll delayed by two display periods shortens the next measured
    // interval. The impulse filter must still allow a subsequent stable lift.
    setup();
    for (int i=0; i<85; ++i) {
        if (i==22) now+=33200;
        if (i==23) now-=33200;
        w+=300;
        if (i>=10) b+=250;
        frame(0);
    }
    for (int i=0; i<9; ++i) { b+=250; frame(0); }
    wait_n(41);
    w-=19000;
    wait_n(16);
    OK(in.mode==FX_DONE && in.water==255 && in.out==210 && scale_waiting(&s),
       "delayed UART sample followed by a stable lift still opens the TDS result");
}
static void check_wire(void)
{
    uint8_t buf[PACKET_BYTES];
    packet_t p={PAIR_FILTER,0xfffffffeu,-22789,30200},q={0};
    decoder_t d={0};
    wire_encode(buf,p);
    int n=0;
    for (int i=0;i<9;i++) n+=wire_push(&d,buf[i],&q);
    for (int i=0;i<PACKET_BYTES;i++) n+=wire_push(&d,buf[i],&q);
    OK(n==1 && p.type==q.type && p.id==q.id && p.a==q.a && p.b==q.b,"wire resynchronizes after truncation, preserves signed centigrams");
    buf[8]^=1;
    n=0;
    for (int i=0;i<PACKET_BYTES;i++) n+=wire_push(&d,buf[i],&q);
    OK(!n,"damaged packet dropped");
}
static void check_touch(void)
{
    flow_touch_t touch = {0};
    OK(flow_touch(&touch, 1) == 1 && flow_touch(&touch, 2) == 1,
       "sliding across the screen keeps the original button");
    OK(flow_touch(&touch, 0) == 1 && flow_touch(&touch, 0) == 1 && flow_touch(&touch, 2) == 1,
       "two missed touch polls do not release the button");
    OK(flow_touch(&touch, 0) == 1 && flow_touch(&touch, 0) == 1 && flow_touch(&touch, 0) == 0 &&
       flow_touch(&touch, 2) == 2, "three empty polls allow a new button press");
}

int main(void) { check_touch(); check_dose(); check_brew(); check_wire(); }
