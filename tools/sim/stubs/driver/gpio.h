#pragma once
#include "esp_err.h"
#include <stdint.h>
#define GPIO_IS_VALID_GPIO(p) ((p)>=0 && (p)<54)
#define GPIO_IS_VALID_OUTPUT_GPIO(p) GPIO_IS_VALID_GPIO(p)
enum {GPIO_MODE_DISABLE,GPIO_MODE_INPUT,GPIO_MODE_OUTPUT};
typedef struct {uint64_t pin_bit_mask; int mode;} gpio_config_t;
esp_err_t gpio_config(const gpio_config_t *cfg);
esp_err_t gpio_set_level(int pin,int value);
int gpio_get_level(int pin);
esp_err_t gpio_hold_en(int pin);
esp_err_t gpio_hold_dis(int pin);
