#define _POSIX_C_SOURCE 200809L
#include <time.h>
#include <stdio.h>
#include <stdlib.h>
#include "fx.h"
static uint8_t fb[2][240*960*3];
static long long ns(void){
    struct timespec ts;
    clock_gettime(CLOCK_THREAD_CPUTIME_ID,&ts);
    return ts.tv_sec * 1000000000LL + ts.tv_nsec;
}
static int compare(const void *a,const void *b){
    long long x=*(const long long *)a, y=*(const long long *)b;
    return (x>y)-(x<y);
}
int main(void){
    const fx_alloc_t alloc={malloc,malloc};
    if (!fx_init(&alloc)) return 1;
    static long long times[3][6300],sum[3];
    int n[3]={0};
    fx_demo_start();
    for(int i=0;i<6300;i++){
        fx_input_t in;
        const float dt=1.f/60, t=i*dt;
        if (!fx_demo_step(dt,fx_demo_hand(t),&in)){fx_black(fb[i&1]);continue;}
        in.t=t;in.dt=dt;
        long long start=ns();
        fx_target(fb[i&1]);
        fx_update(0,&in);
        for(int p=0;p<fx_passes(0);p++)
            for(int c=0;c<2;c++) fx_work(0,p,c,2,fb[i&1]);
        long long cost=ns()-start;
        times[in.mode][n[in.mode]++]=cost;
        sum[in.mode]+=cost;
    }
    puts("host 105s @ 60Hz, single thread both halves, CPU ms/frame mean p95 max");
    for(int i=0;i<3;i++){
        qsort(times[i],n[i],sizeof(long long),compare);
        printf("%s %d %.3f %.3f %.3f\n",((const char*[]){"idle","brew","done"})[i],n[i],
               sum[i]/1e6/n[i],times[i][n[i]*95/100]/1e6,times[i][n[i]-1]/1e6);
    }
}
