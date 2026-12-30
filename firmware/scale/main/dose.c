// SPDX-License-Identifier: Apache-2.0
#include "dose.h"
#include "sdkconfig.h"

#if CONFIG_APP_BUILD_TYPE_RAM
// No NVS initialization and no simulated successful writes in the RAM image.
uint16_t dose_begin(void) { return 0; }
void dose_poll(flow_t *f)
{
    if (f->save_requested) flow_saved(f,f->writing_dg,false);
}
#else
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "esp_log.h"
#include "dose_store.h"
static QueueHandle_t requests, replies;
typedef struct {uint16_t dg; bool ok;} result_t;

static void writer(void *arg)
{
    (void)arg;
    for (;;) {
        result_t r;
        if (xQueueReceive(requests,&r.dg,portMAX_DELAY)) {
            esp_err_t err=dose_store(r.dg);
            r.ok=err==ESP_OK;
            if (!r.ok) ESP_LOGE("dose","commit failed (%d)",(int)err);
            xQueueSend(replies,&r,portMAX_DELAY);
        }
    }
}
uint16_t dose_begin(void)
{
    uint16_t dg=0;
    esp_err_t err=dose_load(&dg);
    if (err!=ESP_OK) {
        ESP_LOGE("dose","NVS unavailable (%d); no erase, read-only defaults",(int)err);
        return 0;
    }
    requests=xQueueCreate(1,sizeof(uint16_t));
    replies=xQueueCreate(1,sizeof(result_t));
    if (!requests || !replies || xTaskCreate(writer,"dose",4096,NULL,3,NULL)!=pdPASS) {
        ESP_LOGE("dose","storage worker unavailable");
        requests=NULL;
    }
    return dg;
}
void dose_poll(flow_t *f)
{
    result_t r;
    if (requests && xQueueReceive(replies,&r,0)) flow_saved(f,r.dg,r.ok);
    if (f->save_requested) {
        f->save_requested=false;
        if (!requests || !xQueueSend(requests,&f->writing_dg,0)) flow_saved(f,f->writing_dg,false);
    }
}
#endif
