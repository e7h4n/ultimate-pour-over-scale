// SPDX-License-Identifier: Apache-2.0
#include "dose_store.h"
#include "flow.h"
#include "nvs.h"
#include "nvs_flash.h"
#define SPACE "float_scale"
#define KEY "dose_dg_v1"
esp_err_t dose_load(uint16_t *dg)
{
    *dg=0;
    esp_err_t err=nvs_flash_init();
    if (err!=ESP_OK) return err;
    nvs_handle_t h;
    err=nvs_open(SPACE,NVS_READONLY,&h);
    if (err==ESP_ERR_NVS_NOT_FOUND) return ESP_OK;
    if (err!=ESP_OK) return err;
    uint16_t v=0;
    err=nvs_get_u16(h,KEY,&v);
    nvs_close(h);
    if (err==ESP_ERR_NVS_NOT_FOUND) return ESP_OK;
    if (err==ESP_OK && v>=FLOW_DOSE_MIN_DG && v<=FLOW_DOSE_MAX_DG) *dg=v;
    return err; // An out-of-range key is replaceable; no erase.
}
esp_err_t dose_store(uint16_t dg)
{
    if (dg<FLOW_DOSE_MIN_DG || dg>FLOW_DOSE_MAX_DG) return ESP_ERR_INVALID_ARG;
    nvs_handle_t h;
    esp_err_t err=nvs_open(SPACE,NVS_READWRITE,&h);
    if (err!=ESP_OK) return err;
    err=nvs_set_u16(h,KEY,dg);
    if (err==ESP_OK) err=nvs_commit(h);
    nvs_close(h);
    return err;
}
