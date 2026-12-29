#pragma once
#include <assert.h>
typedef int esp_err_t;
#define ESP_OK 0
#define ESP_ERR_NOT_FOUND 0x105
#define ESP_ERR_NVS_NOT_FOUND 0x1102
#define ESP_ERR_INVALID_ARG 0x102
#define ESP_ERR_INVALID_RESPONSE 0x108
#define ESP_ERR_NO_MEM 0x101
#define ESP_ERROR_CHECK(v) assert((v)==ESP_OK)
#define ESP_ERROR_CHECK_WITHOUT_ABORT(v) assert((v)==ESP_OK)
