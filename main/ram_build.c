/* SPDX-License-Identifier: Apache-2.0
 * Only compiled into the RAM-loadable validation build (CONFIG_APP_BUILD_TYPE_RAM, see sdkconfig.ram).
 * That build is started from the ROM download mode and never uses the SPI flash; the regular start-up
 * would stop when it cannot identify the flash chip in that state, so the flash driver start is skipped. */
#include "esp_err.h"
#include "esp_rom_sys.h"

esp_err_t __wrap_esp_flash_init_default_chip(void)
{
    esp_rom_printf("RAM build: SPI flash driver not started, flash left untouched\n");
    return ESP_OK;
}
