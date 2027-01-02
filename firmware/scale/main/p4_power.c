// SPDX-License-Identifier: Apache-2.0
#include "sdkconfig.h"
#include "p4_power.h"
#include "link.h"
#ifdef CONFIG_FLOAT_NFC
#include "nfc_reader.h"
#endif
#include "bridge_adc.h"
#include "board_pins.h"
#include "c53_audio.h"
#include "c53_power_sense.h"
#ifdef CONFIG_FLOAT_FLASH_LOG
#include "flash_log.h"
#endif

// At 60 Hz this is ~250 ms. Longer than the driver's 10-poll I2C backoff.
#define QUIET_POLLS 15
static unsigned quiet;
static uint32_t last_errors;
static bool accepting;

void p4_power_init(void)
{
    const gpio_config_t out = {.pin_bit_mask = 1ULL << OFF_PIN, .mode = GPIO_MODE_OUTPUT};
    ESP_ERROR_CHECK(gpio_set_level(OFF_PIN, 0));
    ESP_ERROR_CHECK(gpio_config(&out));
    quiet = last_errors = 0;
    accepting = false;
}

bool p4_power_touch(bool down, uint32_t errors)
{
    // The finger that woke the C6 can still be down after P4 cold boot.
    // Suppress it until release, including across missed I2C polls.
    if (down || errors != last_errors) quiet = 0;
    else if (quiet < QUIET_POLLS) ++quiet;
    last_errors = errors;
    if (quiet == QUIET_POLLS) accepting = true;
    return accepting && down;
}

bool p4_power_can_stop(const flow_t *f)
{
#ifdef CONFIG_FLOAT_NFC
    if (!reader_idle()) return false;
#endif
    if (f->state != FLOW_OFF || quiet < QUIET_POLLS) return false;
    // dose_poll clears writing_dg only after the NVS worker has replied.
    if (f->save_requested || f->writing_dg) return false;
#ifdef CONFIG_FLOAT_FLASH_LOG
    if (!flash_log_ready_for_off()) return false;
#endif
    return true;
}

void p4_power_finish(void)
{
    c53_audio_stop();
    c53_power_sense_stop();
    bridge_adc_stop();
    link_quiesce();
    ESP_ERROR_CHECK(p4_link_panel_stop());
    // Last action before the control task exits. Stay high until power loss.
    ESP_ERROR_CHECK(gpio_set_level(OFF_PIN, 1));
}
