// SPDX-License-Identifier: Apache-2.0
#include "sdkconfig.h"
#include "link.h"
#include "esp_err.h"
#include "esp_log.h"
#include "driver/gpio.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static uint32_t sequence, seen;
static uint32_t next_sequence(void) {
    if (!++sequence) sequence=1;
    return sequence;
}

#if CONFIG_IDF_TARGET_ESP32C6
#include "driver/sdio_slave.h"
#include "soc/sdio_slave_pins.h"
_Static_assert(SDIO_SLAVE_SLOT0_IOMUX_PIN_NUM_CMD==18 && SDIO_SLAVE_SLOT0_IOMUX_PIN_NUM_CLK==19 &&
               SDIO_SLAVE_SLOT0_IOMUX_PIN_NUM_D0==20 && SDIO_SLAVE_SLOT0_IOMUX_PIN_NUM_D1==21 &&
               SDIO_SLAVE_SLOT0_IOMUX_PIN_NUM_D2==22 && SDIO_SLAVE_SLOT0_IOMUX_PIN_NUM_D3==23,
               "unexpected C6 SDIO mux");
#define BUS_MASK ((0x3FULL<<18)|(1ULL<<2)|(1ULL<<3))

static void high_z(void) {
    const gpio_config_t inactive={.pin_bit_mask=BUS_MASK,.mode=GPIO_MODE_INPUT};
    ESP_ERROR_CHECK(gpio_config(&inactive));
}
void link_start(void) {
    high_z();
    for (int i=18;i<=23;i++) ESP_ERROR_CHECK(gpio_hold_dis(i));
    sdio_slave_config_t cfg={.sending_mode=SDIO_SLAVE_SEND_PACKET,
        .send_queue_size=2,.recv_buffer_size=128,.flags=SDIO_SLAVE_FLAG_DEFAULT_SPEED};
    ESP_ERROR_CHECK(sdio_slave_initialize(&cfg));
    // First-article setting only. C6 drives CMD and D0..D3, never CLK.
    for (int pin=18;pin<=23;pin++) {
        if (pin!=19) ESP_ERROR_CHECK(gpio_set_drive_capability(pin,GPIO_DRIVE_CAP_1));
    }
    for (unsigned i=32;i<64;i++) ESP_ERROR_CHECK(sdio_slave_write_reg(i,0));
    ESP_ERROR_CHECK(sdio_slave_start());
}
void link_quiesce(void) {
    sdio_slave_stop();
    sdio_slave_deinit();
    high_z();
    // No pull-ups on the living side of the bus after V33 falls.
    for (int i=18;i<=23;i++) ESP_ERROR_CHECK(gpio_hold_en(i));
}
bool link_poll(packet_t *p) {
    uint8_t slot[SLOT_BYTES];
    for (int i=0;i<SLOT_BYTES;i++) slot[i]=sdio_slave_read_reg(ARM_REG+i);
    return slot_decode(slot,ARM,&seen,p);
}
void link_send(packet_t p) {
    if (p.type!=TDS) return;
    uint8_t slot[SLOT_BYTES];
    slot_encode(slot,p,next_sequence());
    ESP_ERROR_CHECK(sdio_slave_write_reg(TDS_REG,0));
    for (int i=1;i<SLOT_BYTES;i++) ESP_ERROR_CHECK(sdio_slave_write_reg(TDS_REG+i,slot[i]));
    ESP_ERROR_CHECK(sdio_slave_write_reg(TDS_REG,slot[0]));
}
#else
#include "driver/sdmmc_host.h"
#include "sdmmc_cmd.h"
#include "sd_protocol_defs.h"
#include "../../../pcb/A5-R4E/Firmware/f33_pins.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "esp_timer.h"
#include <stdatomic.h>

// ESP32-P4 routes slot 1 via the GPIO matrix. Slot 0 is unused.
_Static_assert(F33_RAD0==45 && F33_RAD1==46 && F33_RAD2==47 && F33_RAD3==48 &&
               F33_RAD_CLK==49 && F33_RAD_CMD==50, "A5 R4D direct mount SDIO pins required");
static const gpio_num_t radio_pins[] = {
    F33_RAD0, F33_RAD1, F33_RAD2, F33_RAD3, F33_RAD_CMD, F33_RAD_CLK
};
static QueueHandle_t tx,rx;
static SemaphoreHandle_t parked;
static atomic_bool stopping;
static sdmmc_card_t card;
static bool host_slot;
static esp_err_t open_slot(void) {
    sdmmc_host_t host=SDMMC_HOST_DEFAULT();
    host.slot=SDMMC_HOST_SLOT_1;
    host.flags=SDMMC_HOST_FLAG_1BIT | SDMMC_HOST_FLAG_4BIT | SDMMC_HOST_FLAG_DEINIT_ARG;
    host.max_freq_khz=SDMMC_FREQ_DEFAULT;
    sdmmc_slot_config_t slot=SDMMC_SLOT_CONFIG_DEFAULT();
    slot.width=4;
    slot.cmd=F33_RAD_CMD; slot.clk=F33_RAD_CLK;
    slot.d0=F33_RAD0; slot.d1=F33_RAD1; slot.d2=F33_RAD2; slot.d3=F33_RAD3;
    esp_err_t err=sdmmc_host_init();
    if (err!=ESP_OK) return err;
    if ((err=sdmmc_host_init_slot(host.slot,&slot))!=ESP_OK) return err;
    host_slot=true;
    if ((err=sdmmc_card_init(&host,&card))!=ESP_OK) return err;
    // Data and command lines have no series part. R64 damps CLK.
    for (size_t i=0; i<sizeof radio_pins/sizeof *radio_pins; ++i) {
        gpio_num_t pin=radio_pins[i];
        ESP_ERROR_CHECK(gpio_set_drive_capability(pin,pin==F33_RAD_CLK ? GPIO_DRIVE_CAP_2 : GPIO_DRIVE_CAP_1));
    }
    if (!card.is_sdio || sdmmc_host_get_slot_width(host.slot)!=4) return ESP_ERR_INVALID_STATE;
    uint8_t en;
    // Check the card itself. A four-wire host config alone cannot prove negotiation.
    if ((err=sdmmc_io_read_byte(&card,0,SD_IO_CCCR_BUS_WIDTH,&en))!=ESP_OK) return err;
    if ((en&3)!=CCCR_BUS_WIDTH_4) return ESP_ERR_INVALID_STATE;
    if ((err=sdmmc_io_read_byte(&card,0,SD_IO_CCCR_FN_ENABLE,&en))!=ESP_OK) return err;
    if ((err=sdmmc_io_write_byte(&card,0,SD_IO_CCCR_FN_ENABLE,en|2,NULL))!=ESP_OK) return err;
    int64_t end=esp_timer_get_time()+100000;
    do {
        if ((err=sdmmc_io_read_byte(&card,0,SD_IO_CCCR_FN_READY,&en))!=ESP_OK) return err;
        if (en&2) return ESP_OK;
        vTaskDelay(1);
    } while (esp_timer_get_time()<end);
    return ESP_ERR_TIMEOUT;
}
static void radio_task(void *arg) {
    (void)arg;
    packet_t p;
    // DMA must not point into a PSRAM stack.
    static DMA_ATTR uint8_t reg[SLOT_BYTES];
    esp_err_t err=ESP_OK;
    while (!atomic_load(&stopping)) {
        if (xQueueReceive(tx,&p,pdMS_TO_TICKS(50)+1)) {
            slot_encode(reg,p,next_sequence());
            err=sdmmc_io_write_bytes(&card,1,SLOT_ADDR,reg,sizeof reg);
            if (err!=ESP_OK) break;
        }
        err=sdmmc_io_read_bytes(&card,1,SLOT_ADDR+SLOT_BYTES,reg,sizeof reg);
        if (err!=ESP_OK) break;
        if (slot_decode(reg,TDS,&seen,&p)) xQueueOverwrite(rx,&p);
    }
    if (err!=ESP_OK) ESP_LOGE("radio","SDIO stopped: %s",esp_err_to_name(err));
    xSemaphoreGive(parked);
    vTaskDelete(NULL);
}
static bool online;
void link_start(void) {
    const gpio_config_t uart_off={.pin_bit_mask=(1ULL<<F33_LINK_TX)|(1ULL<<F33_LINK_RX),.mode=GPIO_MODE_INPUT};
    ESP_ERROR_CHECK(gpio_config(&uart_off));
    esp_err_t e=open_slot();
    if (e!=ESP_OK) {
        ESP_LOGE("radio","No SDIO link, TDS unavailable: %s",esp_err_to_name(e));
        return;
    }
    tx=xQueueCreate(1,sizeof(packet_t));rx=xQueueCreate(1,sizeof(packet_t));
    parked=xSemaphoreCreateBinary();
    ESP_ERROR_CHECK(tx && rx && parked ? ESP_OK : ESP_ERR_NO_MEM);
    ESP_ERROR_CHECK(xTaskCreate(radio_task,"c6_sdio",4096,NULL,3,NULL)==pdPASS ? ESP_OK : ESP_ERR_NO_MEM);
    online=true;
}
bool link_poll(packet_t *p) { return online && xQueueReceive(rx,p,0)==pdTRUE; }
void link_send(packet_t p) { if (online && p.type==ARM) xQueueOverwrite(tx,&p); }
void link_quiesce(void) {
    if (online) {
        atomic_store(&stopping,true);
        xSemaphoreTake(parked,portMAX_DELAY);
        online=false;
    }
    if (host_slot) ESP_ERROR_CHECK(sdmmc_host_deinit_slot(SDMMC_HOST_SLOT_1));
    uint64_t mask=0;
    for (size_t i=0; i<sizeof radio_pins/sizeof *radio_pins; ++i) mask |= 1ULL<<radio_pins[i];
    const gpio_config_t hi_z={.pin_bit_mask=mask,.mode=GPIO_MODE_INPUT};
    ESP_ERROR_CHECK(gpio_config(&hi_z));
}
#endif
