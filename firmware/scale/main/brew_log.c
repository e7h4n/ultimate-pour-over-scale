// SPDX-License-Identifier: Apache-2.0
#include "brew_log.h"

brew_event_t brew_event(const scale_t *s, input_pair_t sample)
{
    bool automatic = s->f.state == FLOW_DONE && s->duo.phase == CW_DUO_ENDED;
    return (brew_event_t){
        .sample = sample, .onset_us = s->onset_us, .cup = s->cup,
        .state = s->f.state, .interrupted = s->interrupted,
        .automatic = automatic, .end_us = automatic ? s->duo.end_us : sample.us,
        .zero = {s->duo.zero[0], s->duo.zero[1]},
        .water = s->water, .out = s->out,
        .dose_dg = (uint16_t)(s->f.dose * 10.f + 0.5f),
        .tds_milli = (uint32_t)(s->f.tds * 1000.f + 0.5f)
    };
}

static bool sample_row(brew_log_t *l,input_pair_t p)
{
    cup_header *h=&l->head;
    if(h->n>=CUP_MAX_SAMPLES || h->onset<0 || p.us<h->onset || p.us-h->onset>INT32_MAX) return false;
    l->gap|=p.gap;
    l->records[h->n++]=(pair_record){
        (uint32_t)(p.us-h->onset) | (p.gap?UINT32_C(0x80000000):0),p.filter_cg,p.server_cg};
    return true;
}

static bool record(brew_log_t *l,const brew_event_t *e,brew_device *d)
{
    input_pair_t p=e->sample;
    cup_header *h=&l->head;
    if(e->state==FLOW_BREW && l->cup!=e->cup){
        l->cup=e->cup;
        l->done=false;
        if(!l->records || !brew_find_free(d,l->cup,&l->slot)) return false;
        l->active=true;
        *h=(cup_header){.id=l->cup,.onset=e->onset_us,.dose=e->dose_dg,
                        .zero={e->zero[0],e->zero[1]}};
        l->gap=p.us!=e->onset_us;
        // Replay paired centroids from the first rising edge, before confirmation.
        for(unsigned i=l->count;i;--i){
            input_pair_t q=l->history[(l->next+CW_POUR_WEIGHTS-i)%CW_POUR_WEIGHTS];
            if(q.us<e->onset_us) continue;
            if(q.us==e->onset_us) l->gap=false;
            if(!sample_row(l,q)) return false;
        }
        l->count=0;
    }
    if(e->state==FLOW_IDLE && p.sample){
        l->history[l->next]=p;
        l->next=(l->next+1)%CW_POUR_WEIGHTS;
        if(l->count<CW_POUR_WEIGHTS) ++l->count;
    }
    if(!l->active) return true;
    l->gap|=p.gap;
    if(!l->done){
        if(p.sample && !sample_row(l,p)) return false;
        if(e->interrupted && !h->interrupted){
            h->interrupted=1;
            h->interrupt=p.us;
            h->interrupt_after=h->n;
            h->interrupt_gap=l->gap;
        }
        if(e->state==FLOW_BREW) return true;
        h->kind=e->state!=FLOW_DONE?CUP_ABORT:e->automatic?CUP_LIFT:CUP_MANUAL;
        h->end=e->end_us;
        h->water=e->water;
        h->out=e->out;
        h->gap=l->gap;
        if(!brew_save(d,l->slot,h,l->records)) return false;
        l->done=true;
    }
    if(e->state!=FLOW_DONE){l->active=false;return true;}
    if(!e->tds_milli) return true;
    cup_tail t={.us=p.us,.tds=e->tds_milli,.id=l->cup,.gap=l->gap};
    l->active=false;
    return brew_tds(d,l->slot,&t);
}
bool brew_log_write(brew_log_t *l,const brew_event_t *e,brew_device *d)
{
    if(record(l,e,d)) return true;
    l->active=false;
    return false;
}
