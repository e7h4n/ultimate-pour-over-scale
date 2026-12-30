// SPDX-License-Identifier: Apache-2.0
#include "tf_mount.h"
#include "board_pins.h"
#include "esp_log.h"
#include "esp_vfs_fat.h"
#include "driver/sdmmc_host.h"
#include "sdmmc_cmd.h"
#ifdef CONFIG_FLOAT_A5_R3
#include "f33_r3_pins.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
static void card_power(bool on)
{
    const gpio_config_t pin={.pin_bit_mask=1ULL<<F33_TF_EN,.mode=GPIO_MODE_OUTPUT};
    if (!on) {
        const gpio_config_t release={.pin_bit_mask=0x3FULL<<39,.mode=GPIO_MODE_INPUT};
        ESP_ERROR_CHECK(gpio_config(&release));
    }
    ESP_ERROR_CHECK(gpio_set_level(F33_TF_EN,on));
    ESP_ERROR_CHECK(gpio_config(&pin));
    if (on) vTaskDelay(pdMS_TO_TICKS(10)+1);
}
#endif

#define ROOT "/tf"
static sdmmc_card_t *card;

const char *tf_mount(void)
{
    sdmmc_host_t host = SDMMC_HOST_DEFAULT();
#ifdef CONFIG_FLOAT_A5_R3
    _Static_assert(CONFIG_FLOAT_TF_CLK==43 && CONFIG_FLOAT_TF_CMD==44 && CONFIG_FLOAT_TF_D0==39, "R3 Slot 0 pinout");
    const gpio_config_t detect={.pin_bit_mask=1ULL<<F33_TF_CD,.mode=GPIO_MODE_INPUT};
    ESP_ERROR_CHECK(gpio_config(&detect));
    if (gpio_get_level(F33_TF_CD)) return NULL;
    card_power(true);
    host.slot=SDMMC_HOST_SLOT_0;
    host.flags=SDMMC_HOST_FLAG_1BIT | SDMMC_HOST_FLAG_4BIT | SDMMC_HOST_FLAG_DEINIT_ARG;
    sdmmc_slot_config_t slot=SDMMC_SLOT_CONFIG_DEFAULT();
    slot.width=4;
    slot.clk=F33_TF_CLK; slot.cmd=F33_TF_CMD;
    slot.d0=F33_TF0; slot.d1=F33_TF1; slot.d2=F33_TF2; slot.d3=F33_TF3;
    slot.cd=F33_TF_CD;
#else
    host.slot = SDMMC_HOST_SLOT_1;
    sdmmc_slot_config_t slot = SDMMC_SLOT_CONFIG_DEFAULT();
    slot.width = 1;
    slot.clk = CONFIG_FLOAT_TF_CLK;
    slot.cmd = CONFIG_FLOAT_TF_CMD;
    slot.d0 = CONFIG_FLOAT_TF_D0;
#endif
    const esp_vfs_fat_sdmmc_mount_config_t config = {
        .format_if_mount_failed = false, .max_files = 1
    };
    esp_err_t err = esp_vfs_fat_sdmmc_mount(ROOT, &host, &slot, &config, &card);
    if (err == ESP_OK) {
#ifdef CONFIG_FLOAT_A5_R3
        // IDF sets IO_MUX drive to 3 during setup. Back it off for logging.
        for (int pin=F33_TF0;pin<=F33_TF_CMD;pin++) {
            ESP_ERROR_CHECK(gpio_set_drive_capability(pin,pin==F33_TF_CLK ? GPIO_DRIVE_CAP_2 : GPIO_DRIVE_CAP_1));
        }
        ESP_LOGI("brew","TF slot 0, %u-bit",1u<<card->log_bus_width);
#endif
        return ROOT;
    }
#ifdef CONFIG_FLOAT_A5_R3
    card_power(false);
#endif
    ESP_LOGW("brew", "TF mount failed: %s", esp_err_to_name(err));
    return NULL;
}

bool tf_unmount(void)
{
    if (esp_vfs_fat_sdcard_unmount(ROOT, card) != ESP_OK) return false;
    card = NULL;
#ifdef CONFIG_FLOAT_A5_R3
    card_power(false);
#endif
    return true;
}
