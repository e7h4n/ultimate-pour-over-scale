// SPDX-License-Identifier: Apache-2.0
// Standalone bring-up only. No external peripherals or display initialization.
#include "driver/usb_serial_jtag.h"
#include "esp_chip_info.h"
#include "esp_err.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "../../scale/main/a5_console.h"

void app_main(void)
{
    usb_serial_jtag_driver_config_t cfg = USB_SERIAL_JTAG_DRIVER_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(usb_serial_jtag_driver_install(&cfg));
    esp_chip_info_t chip;
    esp_chip_info(&chip);
    a5_line line = {0};
    unsigned char c;
    char reply[A5_REPLY_SIZE];
    for (;;) {
        if (usb_serial_jtag_read_bytes(&c, 1, pdMS_TO_TICKS(100)) != 1) continue;
        if (a5_rx(&line, c, chip.revision, reply)) {
            strcat(reply, "\r\n");
            usb_serial_jtag_write_bytes(reply, strlen(reply), pdMS_TO_TICKS(100));
        }
    }
}
