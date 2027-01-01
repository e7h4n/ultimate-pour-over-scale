// SPDX-License-Identifier: Apache-2.0
#include "r3_aux.h"
#include "../../../pcb/A5-R4E/Firmware/f33_pins.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "driver/gpio.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static i2c_master_dev_handle_t aux;

static int reg_read(uint8_t reg)
{
    uint8_t p[2];
    if (i2c_master_transmit_receive(aux,&reg,1,p,2,20)!=ESP_OK) return -1;
    return ((int)p[0]<<8)|p[1];
}

// Single-shot mode, single-ended AINx vs GND, 250 SPS, comparator disabled.
// Only called at startup and by the NFC worker before powering the reader.
static int single(unsigned channel)
{
    if (!aux || channel>2) return -1;
    const unsigned pga=channel==2?2:1;  // 2.048 V for SYS, 4.096 V for NTC and T_EX
    const unsigned cfg=0x8000|((4+channel)<<12)|(pga<<9)|0x01a3;
    const uint8_t cmd[]={1,cfg>>8,cfg&255};
    if (i2c_master_transmit(aux,cmd,sizeof cmd,20)!=ESP_OK) return -1;
    const int64_t deadline=esp_timer_get_time()+40000;
    do {
        vTaskDelay(1);
        int status=reg_read(1);
        if (status<0 || ((unsigned)status&0x7fff)!=(cfg&0x7fff)) return -1;
        if (status&0x8000) {
            int sample=reg_read(0);
            return sample>=0 && sample<0x7fff?sample:-1;
        }
    } while (esp_timer_get_time()<deadline);
    return -1;
}

int r3_sys_mv(void)
{
    const int code=single(2);
    // 62.5 microvolts/LSB and a 33 k / 10 k divider.
    return code<0?-1:(code*43+80)/160;
}

void r3_aux_start(i2c_master_bus_handle_t host)
{
    const gpio_config_t ex={.pin_bit_mask=1ULL<<F33_T_EX,.mode=GPIO_MODE_OUTPUT};
    ESP_ERROR_CHECK(gpio_set_level(F33_T_EX,0));
    ESP_ERROR_CHECK(gpio_config(&ex));
    const i2c_device_config_t cfg={.dev_addr_length=I2C_ADDR_BIT_LEN_7,
        .device_address=F33_ADS1115_ADDR,.scl_speed_hz=100000};
    if (i2c_master_bus_add_device(host,&cfg,&aux)!=ESP_OK) {
        aux=NULL;
        ESP_LOGW("aux","U12 not registered");
        return;
    }
    ESP_ERROR_CHECK(gpio_set_level(F33_T_EX,1));
    vTaskDelay(pdMS_TO_TICKS(2)+1);  // R80/C93 settles before sampling
    const int ref=single(1);
    const int ntc=single(0);
    ESP_ERROR_CHECK(gpio_set_level(F33_T_EX,0));
    if (ref>=22000 && ref<30000 && ntc>=30 && ntc<ref-30) {
        int ohms=10000*ntc/(ref-ntc);
        ESP_LOGI("aux","J6 %d ohm (uncompensated)",ohms);
    } else {
        ESP_LOGW("aux","J6 unqualified A0=%d A1=%d",ntc,ref);
    }
}
