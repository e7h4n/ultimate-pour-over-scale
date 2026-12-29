/* SPDX-License-Identifier: Apache-2.0
 * RAM validation and benchmark images need neither flash writes nor NVS.
 * Leave the chip protection bits alone during early startup, then skip
 * the default flash driver when running from ROM download mode. */
#include "esp_attr.h"
#include "esp_err.h"
#include "esp_rom_sys.h"
#include "sdkconfig.h"

#if !CONFIG_APP_BUILD_TYPE_RAM
#error Flash initialization overrides are only for RAM builds
#endif

// ESP-IDF v5.5.7 provides a weak definition of this early hook.
esp_err_t IRAM_ATTR bootloader_flash_unlock(void)
{
    return ESP_OK;
}

esp_err_t __wrap_esp_flash_init_default_chip(void)
{
    esp_rom_printf("RAM build: SPI flash driver not started, flash left untouched\n");
    return ESP_OK;
}
