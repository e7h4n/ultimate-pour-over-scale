// SPDX-License-Identifier: Apache-2.0
#include "tf_mount.h"
#include "board_pins.h"
#include "esp_log.h"
#include "esp_vfs_fat.h"
#include "driver/sdmmc_host.h"
#include "sdmmc_cmd.h"

#define ROOT "/tf"
static sdmmc_card_t *card;

const char *tf_mount(void)
{
    sdmmc_host_t host = SDMMC_HOST_DEFAULT();
    host.slot = SDMMC_HOST_SLOT_1;
    sdmmc_slot_config_t slot = SDMMC_SLOT_CONFIG_DEFAULT();
    slot.width = 1;
    slot.clk = CONFIG_FLOAT_TF_CLK;
    slot.cmd = CONFIG_FLOAT_TF_CMD;
    slot.d0 = CONFIG_FLOAT_TF_D0;
    const esp_vfs_fat_sdmmc_mount_config_t config = {
        .format_if_mount_failed = false, .max_files = 1
    };
    esp_err_t err = esp_vfs_fat_sdmmc_mount(ROOT, &host, &slot, &config, &card);
    if (err == ESP_OK) return ROOT;
    ESP_LOGW("brew", "TF mount failed: %s", esp_err_to_name(err));
    return NULL;
}

bool tf_unmount(void)
{
    if (esp_vfs_fat_sdcard_unmount(ROOT, card) != ESP_OK) return false;
    card = NULL;
    return true;
}
