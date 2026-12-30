// SPDX-License-Identifier: Apache-2.0
#include "link.h"
#include "sdkconfig.h"
#ifndef CONFIG_FLOAT_SDIO
#include "esp_rom_uart.h"
#include "driver/uart.h"
#include "esp_err.h"
#if defined(CONFIG_FLOAT_UART1) && (CONFIG_FLOAT_TX < 0 || CONFIG_FLOAT_RX < 0 || CONFIG_FLOAT_TX == CONFIG_FLOAT_RX)
#error "Set distinct UART1 TX and RX pins for the board"
#endif
static decoder_t decoder;
static bool stop;
bool link_stop(void) {return stop;}
void link_start(void) {
#ifdef CONFIG_FLOAT_UART1
    const uart_config_t cfg = {.baud_rate=115200,.data_bits=UART_DATA_8_BITS,
        .parity=UART_PARITY_DISABLE,.stop_bits=UART_STOP_BITS_1,.source_clk=UART_SCLK_DEFAULT};
    ESP_ERROR_CHECK(uart_param_config(UART_NUM_1,&cfg));
    ESP_ERROR_CHECK(uart_set_pin(UART_NUM_1,CONFIG_FLOAT_TX,CONFIG_FLOAT_RX,-1,-1));
    ESP_ERROR_CHECK(uart_driver_install(UART_NUM_1,1024,512,0,NULL,0));
#endif
}
bool link_poll(packet_t *p) {
    for (int i=0; i<128; i++) {
        uint8_t c;
#ifdef CONFIG_FLOAT_UART1
        if (uart_read_bytes(UART_NUM_1,&c,1,0)!=1) break;
#else
        if (esp_rom_output_rx_one_char(&c)!=0) break;
#if CONFIG_APP_BUILD_TYPE_RAM
        if (!decoder.n && c==0x21) stop=true;
#endif
#endif
        if (wire_push(&decoder,c,p)) return true;
    }
    return false;
}
void link_send(packet_t p) {
    uint8_t bytes[PACKET_BYTES];
    wire_encode(bytes,p);
#ifdef CONFIG_FLOAT_UART1
    uart_write_bytes(UART_NUM_1,bytes,sizeof bytes);
#else
    for (unsigned i=0; i<sizeof bytes; i++) esp_rom_output_tx_one_char(bytes[i]);
#endif
}
#endif
