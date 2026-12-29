/* SPDX-License-Identifier: Apache-2.0
 * Only compiled into the RAM-loadable validation build (CONFIG_APP_BUILD_TYPE_RAM, see sdkconfig.ram).
 * The ROM download mode starts this build in volatile memory. The regular start-up
 * would stop when it cannot identify the flash chip in that state, so the flash driver start is skipped. */
#include "esp_err.h"
#include "esp_rom_sys.h"

esp_err_t __wrap_esp_flash_init_default_chip(void)
{
    esp_rom_printf("RAM build: SPI flash driver not started, RAM validation only\n");
    return ESP_OK;
}

// IDF v5.5.7 provides this weak override for early chip initialization.
// RAM-only trials do not need to clear any block-protection bits.
#include "esp_attr.h"
#include "sdkconfig.h"
#if !CONFIG_APP_BUILD_TYPE_RAM
#error This override is only for the temporary RAM benchmark
#endif
esp_err_t IRAM_ATTR bootloader_flash_unlock(void)
{
    return ESP_OK;
}
