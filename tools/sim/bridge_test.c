// SPDX-License-Identifier: Apache-2.0
// Exercise the C6 task, with the BLE driver replaced at its event boundary.
#include <stdio.h>
#include <math.h>
#include <stdlib.h>
#include "bridge.c"
static int step, finds, drops, reports;
static bool delivered, requested;
static demo_event_t event;
static packet_t report;
int64_t esp_timer_get_time(void) { return 1000000+step*100000; }
esp_err_t nvs_flash_init(void) {return ESP_OK;}
void transport_init(void) {wifi_setup_synced(0);}
void transport_find_scale(void) {abort();}
void transport_find_rs(void) {finds++;}
void transport_drop_rs(void) {drops++;}
void sim_log(char level,const char *tag,const char *fmt,...) {
    (void)level; (void)tag; (void)fmt; abort();
}
QueueHandle_t xQueueCreate(unsigned n,unsigned size) {
    assert(n && size==sizeof(demo_event_t));
    return (QueueHandle_t)(void*)&event;
}
int xQueueSend(QueueHandle_t q,const void *v,int wait) {
    (void)q;(void)wait;
    assert(!delivered);
    event=*(const demo_event_t *)v;
    delivered=true;
    return 1;
}
void link_start(void) {}
bool link_poll(packet_t *p) {
    if (requested) return false;
    requested=true;
    switch (step) {
        case 1: case 9: *p=(packet_t){ARM,50,0,0}; return true;
        case 10: *p=(packet_t){ARM,0,0,0}; return true;
        case 12: *p=(packet_t){ARM,51,0,0}; return true;
        default: return false;
    }
}
void link_send(packet_t p) {
    reports++;
    report=p;
    assert(p.type==TDS && p.a==1375 && p.b==0);
}
int xQueueReceive(QueueHandle_t q,void *v,int wait) {
    (void)q;(void)wait;
    demo_event_t e={.kind=DE_RS,.epoch=7,.us=esp_timer_get_time()};
    e.data.rs=(rs_event_t){.kind=RS_MEASUREMENT,.tds_percent=1.375f};
    switch (step) {
    case 0: assert(delivered && event.kind==DE_READY); break;
    case 1: e.kind=DE_RS_UP; break;
    case 2: e.epoch=6; break;
    case 3: e.us=700000; break;
    case 4: e.data.rs.tds_percent=NAN; break;
    case 5: e.data.rs.error_flags=1; break;
    case 6: e.data.rs.kind=RS_MEASUREMENT_ERROR; break;
    case 7: assert(finds==1 && reports==0); break;
    case 8: assert(reports==1 && report.id==50); e.data.rs.tds_percent=2.f; break;
    case 9: assert(reports==2 && report.id==50); break;
    case 10: assert(drops==1 && reports==2); break;
    case 11: e.kind=DE_RS_DOWN; break;
    case 12: assert(finds==2 && reports==2); break;
    case 13: e.kind=DE_RS_UP; e.epoch=8; break;
    case 14: assert(reports==2); e.epoch=8; break;
    case 15:
        assert(reports==3 && report.id==51);
        puts("PASS  C6 task: epoch, arm timestamp, error, NaN, duplicate, delivery confirmation and new cup");
        exit(0);
    }
    if (step) demo_post(&e);
    assert(delivered);
    *(demo_event_t*)v=event;
    delivered=requested=false;
    step++;
    return 1;
}
int main(void) {app_main();return 1;}
