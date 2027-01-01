// SPDX-License-Identifier: Apache-2.0
#include "sdkconfig.h"
#include "a5_console.h"
#include "esp_chip_info.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include <unistd.h>
#ifdef CONFIG_FLOAT_FLASH_LOG
#include "flash_log.h"
#endif

#if !CONFIG_ESP_CONSOLE_USB_SERIAL_JTAG
#error "Build A5 with USB Serial/JTAG console"
#endif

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
#ifdef CONFIG_FLOAT_FLASH_LOG
            if (buf[i]=='\n' && !state.bad) {
                state.s[state.n]=0;
                if (flash_log_command(state.s)) {
                    state=(a5_line){0};
                    continue;
                }
            }
#endif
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
