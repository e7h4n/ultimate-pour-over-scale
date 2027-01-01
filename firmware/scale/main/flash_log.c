// SPDX-License-Identifier: Apache-2.0
#include "flash_log.h"
#include "esp_partition.h"
#include "esp_heap_caps.h"
#include <string.h>
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include <stdatomic.h>

#define TAG "brew"
static QueueHandle_t queue;
static flow_state_t state; // last transition accepted from the control task
// Include the event being processed, even when the queue is already empty.
static atomic_uint pending;
static atomic_bool available, exporting, recording;
static brew_device device;
static brew_log_t logbook;

bool flash_log_ready_for_off(void)
{
    return !atomic_load(&exporting) &&
        (!queue || (state==FLOW_OFF && atomic_load(&pending)==0));
}

static bool rd(void *ctx,size_t a,void *p,size_t n)
{
    return esp_partition_read((const esp_partition_t *)ctx,a,p,n)==ESP_OK;
}
static bool wr(void *ctx,size_t a,const void *p,size_t n)
{
    return esp_partition_write((const esp_partition_t *)ctx,a,p,n)==ESP_OK;
}
bool flash_log_command(const char *cmd)
{
    if(strcmp(cmd,"LIST") && strncmp(cmd,"GET ",4)) return false;
    atomic_store(&exporting,true);
    bool idle=atomic_load(&available) && !atomic_load(&recording) && !atomic_load(&pending);
    bool handled=brew_command(idle?&device:NULL,cmd,stdout);
    fflush(stdout);
    atomic_store(&exporting,false);
    return handled;
}

static void writer(void *arg)
{
    (void)arg;
    brew_event_t e;
    while(xQueueReceive(queue,&e,portMAX_DELAY)){
        if(!brew_log_write(&logbook,&e,&device))
            ESP_LOGW(TAG,"archive error or full, check cup %08lx",(unsigned long)e.cup);
        atomic_fetch_sub(&pending,1);
    }
    vTaskDelete(NULL);
}

void flash_log_init(void)
{
    const esp_partition_t *part=esp_partition_find_first(ESP_PARTITION_TYPE_DATA,0x40,"brews");
    if(!part || part->address!=0x810000 || part->size!=CUP_BLOCK*CUP_SLOTS || part->encrypted){
        ESP_LOGE(TAG,"expected raw R4D archive partition");
        return;
    }
    device=(brew_device){(void *)part,rd,wr};
    logbook.records=heap_caps_malloc(CUP_MAX_SAMPLES*sizeof(pair_record),MALLOC_CAP_8BIT|MALLOC_CAP_SPIRAM);
    if(logbook.records) queue=xQueueCreate(64,sizeof(brew_event_t));
    if(queue && xTaskCreate(writer,"archive",6144,NULL,2,NULL)==pdPASS){
        atomic_store(&available,true);
        return;
    }
    if(queue) vQueueDelete(queue);
    queue=NULL;
    heap_caps_free(logbook.records);
    logbook.records=NULL;
    ESP_LOGW(TAG,"archive memory or task unavailable");
}

void flash_log_observe(const scale_t *s, input_pair_t p)
{
    static bool interrupted, tds, gap;
    if (!queue) return;
    atomic_store(&recording,s->f.state==FLOW_BREW || s->f.state==FLOW_OFF);
    bool change = state != s->f.state || interrupted != s->interrupted || tds != (s->f.tds > 0);
    if (!change && (!p.sample || state == FLOW_OFF || state == FLOW_DONE)) return;
    // Reserve space for lift, abort and late TDS even if a write stalls.
    if (!change && uxQueueSpacesAvailable(queue) <= 4) {
        gap = true;
        return;
    }
    p.gap |= gap;
    brew_event_t e = brew_event(s, p);
    atomic_fetch_add(&pending, 1);
    if (xQueueSend(queue, &e, 0) != pdTRUE) {
        atomic_fetch_sub(&pending, 1);
        gap = true;
        return;
    }
    gap = false;
    state = s->f.state;
    interrupted = s->interrupted;
    tds = s->f.tds > 0;
}
