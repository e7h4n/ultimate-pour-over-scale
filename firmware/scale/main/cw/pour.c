// SPDX-License-Identifier: MIT
#include "pour.h"
// k = 0 is the newest entry.
static const cw_pour_weight_t *weight_at(const cw_pour_t *p,unsigned k)
{return &p->weights[(p->weight_next+CW_POUR_WEIGHTS-1-k)%CW_POUR_WEIGHTS];}
void cw_pour_weight(cw_pour_t *p,int64_t us,int32_t cg) {
    if(p->weight_count&&us<=weight_at(p,0)->us)return;
    p->weights[p->weight_next]=(cw_pour_weight_t){.us=us,.cg=cg};
    p->weight_next=(p->weight_next+1)%CW_POUR_WEIGHTS;
    if(p->weight_count<CW_POUR_WEIGHTS)p->weight_count++;
}
static int32_t median(int32_t *v,unsigned n) {
    for(unsigned i=1;i<n;i++) {int32_t x=v[i];unsigned j=i;while(j&&v[j-1]>x) {v[j]=v[j-1];j--;}v[j]=x;}
    return n%2?v[n/2]:(int32_t)(((int64_t)v[n/2-1]+v[n/2])/2);
}
bool cw_pour_zero(const cw_pour_t *p,int64_t end,int32_t *zero_cg) {
    unsigned first=0;
    while(first<p->weight_count&&weight_at(p,first)->us>end)first++;
    for(unsigned j=first;j<p->weight_count;j++) {
        const cw_pour_weight_t *last=weight_at(p,j);
        if(last->us<end-CW_POUR_LOOKBACK_US)break;
        int32_t lo=last->cg,hi=last->cg;unsigned i=j;
        while(i+1<p->weight_count) {
            const cw_pour_weight_t *older=weight_at(p,i+1),*newer=weight_at(p,i);
            if(older->us<end-CW_POUR_LOOKBACK_US||newer->us-older->us>CW_POUR_GAP_US)break;
            int32_t l=older->cg<lo?older->cg:lo,h=older->cg>hi?older->cg:hi;
            if(h-l>CW_POUR_SPREAD_CG)break;
            lo=l;hi=h;i++;
        }
        if(last->us-weight_at(p,i)->us<CW_POUR_PLATEAU_US)continue;
        int32_t values[CW_POUR_WEIGHTS];unsigned n=0;
        for(unsigned k=j;k<=i;k++)values[n++]=weight_at(p,k)->cg;
        *zero_cg=median(values,n);
        return true;
    }
    return false;
}
