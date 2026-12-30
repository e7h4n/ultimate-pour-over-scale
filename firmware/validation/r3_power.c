// SPDX-License-Identifier: Apache-2.0
// Compile the real state transition sources against deterministic I/O stubs.
#include <stdio.h>
#include <stdint.h>
#include <stdbool.h>
#include <assert.h>
#include <string.h>
#include "../../pcb/A5-R3/Firmware/f33_pins.h"
#define CONFIG_FLOAT_SDIO 1
#define CONFIG_FLOAT_C6_POWER 1
#define GPIO_IS_VALID_GPIO(pin) ((pin)>=0 && (pin)<55)
#define GPIO_IS_VALID_OUTPUT_GPIO(pin) GPIO_IS_VALID_GPIO(pin)
#define GPIO_MODE_INPUT 1
#define GPIO_MODE_OUTPUT 2
#define ESP_ERROR_CHECK(e) assert((e)==0)
typedef int esp_err_t;
typedef struct {uint64_t pin_bit_mask;int mode;} gpio_config_t;
static char order[80];
static size_t at;
static int record(char action) { assert(at+1<sizeof order);order[at++]=action;order[at]=0;return 0; }
static int gpio_config(const gpio_config_t *c){assert(c->pin_bit_mask);return 0;}
void link_quiesce(void){record('Q');}

#ifdef TEST_C6
#define CONFIG_FLOAT_P4_EN F33_C6_P4_EN
#define CONFIG_FLOAT_OFF_OK F33_C6_OFF_OK
#define CONFIG_FLOAT_TP_INT F33_C6_TP_INT
#define ESP_ERROR_CHECK_WITHOUT_ABORT(e) ESP_ERROR_CHECK(e)
#define ESP_LOGW(...) ((void)0)
#define ESP_EXT1_WAKEUP_ANY_LOW 4
#define pdMS_TO_TICKS(x) (x)
typedef int esp_sleep_ext1_wakeup_mode_t;
static int ready_input;
static int64_t now;
static int gpio_set_level(int pin,int state){assert(pin==1);return record(state?'E':'X');}
static int gpio_get_level(int pin){assert(pin==14);return ready_input;}
static int gpio_hold_dis(int pin){assert(pin==0||pin==1);return 0;}
static int gpio_hold_en(int pin){assert(pin==1);return record('H');}
static int64_t esp_timer_get_time(void){return now;}
static int esp_sleep_enable_ext1_wakeup_io(uint64_t mask,int mode){
    assert(mask==1 && mode==ESP_EXT1_WAKEUP_ANY_LOW);return record('W');
}
static int nimble_port_stop(void){return record('S');}
static int nimble_port_deinit(void){return record('D');}
static void vTaskDelay(int time){assert(time>=100);record('T');}
static void esp_deep_sleep_start(void){record('Z');}
#include "../scale/c6/main/c6_power.c"
int main(void){
    for (int i=0;i<1000;i++){
        at=0;ready_input=1;now=12345;
        c6_power_start();
        c6_power_poll();now+=100000;c6_power_poll();
        assert(!strcmp(order,"WE")); // high on reset never grants shutdown
        ready_input=0;c6_power_poll();
        ready_input=1;c6_power_poll();now+=39999;c6_power_poll();
        ready_input=0;c6_power_poll();
        now+=200000;ready_input=1;c6_power_poll();
        now+=39999;c6_power_poll();assert(!strcmp(order,"WE"));
        now++;c6_power_poll();assert(!strcmp(order,"WEQXHSDTZ"));
    }
    puts("C6 mock 1000 iterations: active-low EXT1 armed before enable, stale/glitch OFF_OK rejected, 40ms threshold, SDIO stopped before EN low, GPIO hold before deep sleep.");
}
#else
#define CONFIG_FLOAT_OFF_OK F33_OFF_OK
#define CONFIG_FLOAT_TF_LOG 1
#define CONFIG_FLOAT_A5_CALIBRATED 1
#define CONFIG_FLOAT_TF_CLK F33_TF_CLK
#define CONFIG_FLOAT_TF_CMD F33_TF_CMD
#define CONFIG_FLOAT_TF_D0 F33_TF0
#define CONFIG_FLOAT_NFC 1
typedef void *esp_lcd_panel_handle_t;
static bool card_ok,nfc_idle;
static int gpio_set_level(int pin,int state){assert(pin==33);return record(state?'O':'I');}
bool reader_idle(void){return nfc_idle;}
bool tf_card_ready_for_off(void){return card_ok;}
void bridge_adc_stop(void){record('A');}
int p4_link_panel_stop(void){return record('P');}
#include "../scale/main/p4_power.c"
int main(void){
    flow_t f={.state=FLOW_OFF};
    p4_power_init();
    assert(!p4_power_touch(true,0));
    for(int i=0;i<14;i++)assert(!p4_power_touch(false,0));
    assert(!p4_power_touch(false,1));assert(!p4_power_touch(true,1));
    for(int i=0;i<15;i++)assert(!p4_power_touch(false,1));
    assert(p4_power_touch(true,1));assert(!p4_power_can_stop(&f));
    for(int i=0;i<15;i++)p4_power_touch(false,1);
    for(int mask=0;mask<32;mask++){
        nfc_idle=!(mask&1);card_ok=!(mask&2);
        f.writing_dg=(mask&4)?150:0;f.save_requested=!!(mask&8);
        f.state=(mask&16)?FLOW_IDLE:FLOW_OFF;
        assert(p4_power_can_stop(&f)==(mask==0));
    }
    assert(!strcmp(order,"I"));
    p4_power_finish();
    assert(!strcmp(order,"IAQPO"));
    puts("P4 mock: wake touch suppressed through release. 32 NFC, TF, NVS and state combinations. ADC, SDIO and panel stop before OFF_OK.");
}
#endif
