// SPDX-License-Identifier: Apache-2.0
#pragma once
// IDF v5.5.7 on ESP32-P4 rev 3.x. Read dividers, do not set registers.
#ifdef FLOAT_HOST
unsigned psram_mhz(void);
#else
#include "esp_private/rtc_clk.h"
#include "soc/hp_sys_clkrst_struct.h"
#include "soc/spi_mem_s_reg.h"
#include "soc/soc.h"
static unsigned psram_mhz(void)
{
    const uint32_t r = REG_READ(SPI_MEM_S_SRAM_CLK_REG);
    const unsigned div = (r & SPI_MEM_S_SCLK_EQU_SYSCLK_M) ? 1 :
                         ((r & SPI_MEM_S_SCLKCNT_N_M) >> SPI_MEM_S_SCLKCNT_N_S) + 1;
    unsigned core = HP_SYS_CLKRST.peri_clk_ctrl00.reg_psram_core_clk_div_num + 1;
    return rtc_clk_mpll_get_freq() / core / div;
}
#endif
