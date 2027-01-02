// SPDX-License-Identifier: Apache-2.0
#include "sdkconfig.h"
#include "a5_console.h"
#include "bridge_adc.h"
#include "c53_audio.h"
#include "c53_power_sense.h"
#include "esp_chip_info.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include <math.h>
#include <string.h>
#include <unistd.h>
#ifdef CONFIG_FLOAT_FLASH_LOG
#include "flash_log.h"
#endif
#ifdef CONFIG_FLOAT_NFC
#include "nfc_reader.h"
#endif

#if !CONFIG_ESP_CONSOLE_USB_SERIAL_JTAG
#error "Build A5 with USB Serial/JTAG console"
#endif

static bool handle_c53_command(const char *cmd)
{
    if (strcmp(cmd, "DIAG") == 0) {
        c53_power_sense_poll(true);
        c53_power_status_t st;
        c53_power_sense_get(&st);
        const char *chg_s = st.chg == C53_CHG_CHARGING ? "CHARGING" :
                            st.chg == C53_CHG_FULL     ? "FULL" :
                            st.chg == C53_CHG_FAULT    ? "FAULT" : "BATTERY";
        unsigned bean = 0;
#ifdef CONFIG_FLOAT_NFC
        bean = reader_bean_id();
#endif
        printf("DIAG,vbat_mv=%ld,soc=%u,chg=%s,ntc_ohm=%ld,temp_c=%.2f,cs0=0x%02X,cs1=0x%02X,bean=%u\n",
               (long)st.vbat_mv, st.soc_pct, chg_s, (long)st.ntc_ohms,
               (double)(st.temp_valid && isfinite(st.temp_c) ? st.temp_c : -99.0f),
               bridge_adc_config_byte(0), bridge_adc_config_byte(1), bean);
        fflush(stdout);
        return true;
    }
    if (strcmp(cmd, "BEEP") == 0) {
        c53_audio_play(C53_CUE_DOSE_LOCK);
        printf("OK,BEEP\n");
        fflush(stdout);
        return true;
    }
    return false;
}

static void serve(void *arg)
{
    (void)arg;
    esp_chip_info_t chip;
    esp_chip_info(&chip);
    a5_line state = {0};
    unsigned char buf[64];
    char reply[A5_REPLY_SIZE];
    for (;;) {
        ssize_t n = read(STDIN_FILENO, buf, sizeof buf);
        for (ssize_t i = 0; i < n; i++) {
            if (buf[i] == '\n' && !state.bad) {
                state.s[state.n] = 0;
                if (handle_c53_command(state.s)) {
                    state = (a5_line){0};
                    continue;
                }
#ifdef CONFIG_FLOAT_FLASH_LOG
                if (flash_log_command(state.s)) {
                    state = (a5_line){0};
                    continue;
                }
#endif
            }
            if (a5_rx(&state, buf[i], chip.revision, reply)) {
                printf("%s\n", reply);
                fflush(stdout);
            }
        }
        vTaskDelay(n > 0 ? 1 : pdMS_TO_TICKS(30) + 1);
    }
}

void a5_console_start(void)
{
    if (xTaskCreate(serve, "a5_usb", 6144, NULL, 2, NULL) != pdPASS)
        ESP_LOGE("USB", "Cannot start A5 serial diagnostics");
}
