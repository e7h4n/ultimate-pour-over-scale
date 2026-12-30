/* SPDX-License-Identifier: Apache-2.0 */
#include "gt9886.h"
#include <string.h>
#include "driver/gpio.h"
#include "driver/i2c_master.h"
#include "esp_check.h"
#ifdef CONFIG_FLOAT_A5_R3
#include "r3_aux.h"
#endif
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#define ADDR 0x5D
#define REG_COOR 0x4100      /* status, touch count, points; write 0 to acknowledge */
#define REG_PID 0x4535       /* 4 ASCII characters, "9886" */
#define REG_DOZE_CTRL 0x30F0 /* 0xAA: stay awake, 0xCC: allow doze */
#define REG_DOZE_STAT 0x3100 /* 0xBB once awake */
#define DOZE_DISABLE 0xAA
#define DOZE_DISABLED 0xBB
#define EVT_TOUCH 0x80
#define IO_MS 30

static const char *TAG = "gt9886";
static i2c_master_bus_handle_t s_bus;
static i2c_master_dev_handle_t s_dev;
static bool s_down;
static uint16_t s_x, s_y;
static unsigned s_logged, s_pause, s_failed;
static uint32_t s_errors;

static esp_err_t rd(uint16_t reg, uint8_t *buf, size_t len)
{
    const uint8_t a[2] = {reg >> 8, reg & 0xff};
    return i2c_master_transmit_receive(s_dev, a, 2, buf, len, IO_MS);
}

static esp_err_t wr1(uint16_t reg, uint8_t value)
{
    const uint8_t a[3] = {reg >> 8, reg & 0xff, value};
    return i2c_master_transmit(s_dev, a, 3, IO_MS);
}

/* Outside of its interrupt the controller may doze; the vendor driver keeps it awake like this before register access. */
static bool stay_awake(int tries)
{
    uint8_t st = 0;
    wr1(REG_DOZE_CTRL, DOZE_DISABLE);
    vTaskDelay(pdMS_TO_TICKS(2));
    for (int i = 0; i < tries; i++) {
        if (rd(REG_DOZE_STAT, &st, 1) == ESP_OK) {
            if (st == DOZE_DISABLED) {
                return true;
            }
            if (st != DOZE_DISABLE) {
                wr1(REG_DOZE_CTRL, DOZE_DISABLE);
            }
        }
        vTaskDelay(pdMS_TO_TICKS(10));
    }
    ESP_LOGW(TAG, "doze state 0x%02x (expected 0x%02x)", st, DOZE_DISABLED);
    return false;
}

esp_err_t gt9886_start(void)
{
    if (s_dev) {
        return ESP_OK; /* already running */
    }
    const gpio_config_t rst = {.pin_bit_mask = 1ULL << GT9886_PIN_RST, .mode = GPIO_MODE_OUTPUT};
    ESP_RETURN_ON_ERROR(gpio_config(&rst), TAG, "reset pin");
#ifdef CONFIG_FLOAT_A5_R3
    const int assert_reset = 1;  // Q2 open drain
#else
    const int assert_reset = 0;
#endif
    ESP_RETURN_ON_ERROR(gpio_set_level(GT9886_PIN_RST, assert_reset), TAG, "assert reset");
    vTaskDelay(pdMS_TO_TICKS(10) + 1);
    ESP_RETURN_ON_ERROR(gpio_set_level(GT9886_PIN_RST, !assert_reset), TAG, "release reset");
    vTaskDelay(pdMS_TO_TICKS(120));

    const i2c_master_bus_config_t bus = {
        .i2c_port = -1,
        .sda_io_num = GT9886_PIN_SDA,
        .scl_io_num = GT9886_PIN_SCL,
        .clk_source = I2C_CLK_SRC_DEFAULT,
        .glitch_ignore_cnt = 7,
        .flags.enable_internal_pullup = true,
    };
    ESP_RETURN_ON_ERROR(i2c_new_master_bus(&bus, &s_bus), TAG, "I2C bus");
    /* 0x18 is the audio codec on the P4-NANO: it tells a dead bus from a missing touch controller */
    esp_err_t touch = i2c_master_probe(s_bus, ADDR, 50);
#ifndef CONFIG_FLOAT_A5_R3
    esp_err_t codec = i2c_master_probe(s_bus, 0x18, 50);
    ESP_LOGI(TAG, "I2C on GPIO%d/GPIO%d: touch 0x%02x %s, board codec 0x18 %s", GT9886_PIN_SDA, GT9886_PIN_SCL, ADDR,
             touch == ESP_OK ? "answers" : "silent", codec == ESP_OK ? "answers" : "silent");
#endif
    if (touch != ESP_OK) {
        i2c_del_master_bus(s_bus);
        s_bus = NULL;
        gpio_set_level(GT9886_PIN_RST, 0);
        return ESP_ERR_NOT_FOUND;
    }
    const i2c_device_config_t dev = {.dev_addr_length = I2C_ADDR_BIT_LEN_7, .device_address = ADDR, .scl_speed_hz = 100000};
    ESP_RETURN_ON_ERROR(i2c_master_bus_add_device(s_bus, &dev, &s_dev), TAG, "I2C device");
    bool awake = stay_awake(20);
    uint8_t pid[5] = {0};
    esp_err_t e = rd(REG_PID, pid, 4);
    for (int i = 0; i < 4; i++) {
        if (pid[i] < 0x20 || pid[i] > 0x7e) {
            pid[i] = '?';
        }
    }
    ESP_LOGI(TAG, "product ID \"%s\" (read 0x%x, expected \"9886\"), awake %d", pid, e, awake);
#ifdef CONFIG_FLOAT_A5_R3
    if (e!=ESP_OK || memcmp(pid,"9886",4)!=0) {
        i2c_master_bus_rm_device(s_dev);
        i2c_del_master_bus(s_bus);
        s_dev=NULL;
        s_bus=NULL;
        return ESP_ERR_INVALID_RESPONSE;
    }
    r3_aux_start(s_bus);
#endif
    wr1(REG_COOR, 0); /* drop anything reported before we were listening */
    /* a controller that stops answering must not flood the console while a clip plays; see gt9886_errors() */
    esp_log_level_set("i2c.master", ESP_LOG_NONE);
    return ESP_OK;
}

bool gt9886_touched(uint16_t *x, uint16_t *y)
{
    if (!s_dev) {
        return false;
    }
    /* status, count, one point (id, x lo, x hi, y lo, y hi, w, 2 spare), key, checksum */
    uint8_t b[12] = {0};
    if (s_pause) {
        s_pause--;
    } else if (rd(REG_COOR, b, sizeof b) != ESP_OK) {
        /* leave the bus alone for the next 10 calls (about 0.2 s); after 5 failures in a row wake the controller again */
        b[0] = 0;
        s_errors++;
        s_pause = 10;
        if (++s_failed == 5) {
            s_failed = 0;
            stay_awake(1);
        }
    } else {
        s_failed = 0;
    }
    if (b[0] != 0) {
        if (b[0] & EVT_TOUCH) {
            const unsigned n = b[1] & 0x0f;
            uint8_t sum = 0;
            for (unsigned i = 0; i < sizeof b; i++) {
                sum += b[i];
            }
            /* the checksum covers 8 * n + 4 bytes, i.e. these 12 for up to one finger */
            if (n == 0) {
                s_down = false;
            } else if (n > 1 || sum == 0) {
                s_down = true;
                s_x = b[3] | b[4] << 8;
                s_y = b[5] | b[6] << 8;
            }
            if (s_logged < 12) {
                s_logged++;
                ESP_LOGI(TAG, "report %02x %02x: fingers %u, x %u, y %u, checksum %s", b[0], b[1], n, b[3] | b[4] << 8,
                         b[5] | b[6] << 8, sum == 0 ? "ok" : "differs");
            }
        } else if (s_logged < 12) {
            s_logged++;
            ESP_LOGI(TAG, "other event 0x%02x acknowledged", b[0]);
        }
        wr1(REG_COOR, 0);
    }
    if (x) {
        *x = s_x;
    }
    if (y) {
        *y = s_y;
    }
    return s_down;
}

uint32_t gt9886_errors(void)
{
    return s_errors;
}

esp_err_t gt9886_allow_doze(void)
{
    if (!s_dev || s_down) return ESP_ERR_INVALID_STATE;
    // Do not send deep sleep. The interrupt must still wake the C6 via EXT1.
    return wr1(REG_DOZE_CTRL, 0xcc);
}
