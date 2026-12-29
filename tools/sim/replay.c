// SPDX-License-Identifier: Apache-2.0
#include <stdio.h>
#include <inttypes.h>
#include "scale.h"
static scale_t s;
static int64_t start=-1,onset=-1,end=-1;
static void feed(int64_t ds,int w,int b)
{
    int64_t us=5000000+ds*100000;
    flow_state_t old=s.f.state;
    if (!scale_sample(&s,us,40000+w-b,40000+b,false,true)) return;
    fx_input_t in;
    scale_frame(&s,us,(float)us/1e6f,0.1f,0,&in);
    if (old==FLOW_IDLE && s.f.state==FLOW_BREW) {
        start=ds;
        onset=(s.onset_us-5000000)/100000;
    }
    if (old==FLOW_BREW && s.f.state==FLOW_DONE) end=ds;
}
int main(void) {
    scale_init(&s,150,17);
    for (int i=-40;i<0;i++) feed(i,0,0);
    int64_t ds;
    int w,b;
    while (scanf("%" SCNd64 " %d %d",&ds,&w,&b)==3) feed(ds,w,b);
    if (!feof(stdin)) return 1;
    printf("%" PRId64 " %" PRId64 " %" PRId64 " %d %d %d\n",start,onset,end,s.n,s.water,s.out);
    return 0;
}
