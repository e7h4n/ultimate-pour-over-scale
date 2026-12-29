// SPDX-License-Identifier: Apache-2.0
#include "esp_err.h"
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
