/* SPDX-License-Identifier: Apache-2.0
 * Float 35 C5.3 / U116.1 main board pin map (ESP32-P4NRW32X v3.x + ESP32-C6-MINI-1-N4).
 * Verified 1:1 against pcb/C5.3/Firmware/P4-GPIO.csv, C6-Pins.csv, and Main/Pins.csv.
 */
#pragma once

/* Dual CS1237-SO 24-bit load-cell ADCs (U13=J4 ch0, U14=J5 ch1; no A_PD pin) */
#define F33_A1_CK      1   /* U13.5 SCLK */
#define F33_A1_RDY     39  /* U13.6 DRDY/DOUT */
#define F33_A2_CK      18  /* U14.5 SCLK */
#define F33_A2_RDY     19  /* U14.6 DRDY/DOUT */

/* On-board PN7160A1HN NFC controller (U16, I2C_ADR0=0 I2C_ADR1=0 -> 0x28; no N_PWR_EN) */
#define F33_N_IRQ      3   /* U16.8 IRQ (active high) */
#define F33_N_SDA      4   /* U16.5 I2C_SDA (external 2k pull-up R164) */
#define F33_N_RST      5   /* U16.10 VEN (active high; hold low in sleep) */
#define F33_N_SCL      32  /* U16.7 I2C_SCL (external 2k pull-up R165) */
#define F33_PN7160_ADDR 0x28

/* Goodix GT9886 touch via TCA9517A level shifter (U18) + Q2 inverter */
#define F33_SDA        7   /* U18.6 SDAB */
#define F33_SCL        8   /* U18.7 SCLB */
#define F33_TP_RST_H   22  /* Q2.1 gate (high pulls TP_RST low) */
#define F33_GT9886_ADDR 0x5D

/* Native P4 ADC1 battery voltage & pulsed NTC temperature (no external ADS1115) */
#define F33_T_EX       10  /* R80 (10k 1%) NTC excitation drive */
#define F33_VSENSE_GPIO 16 /* R10 (100k) / R11 (100k) 1:2 divider from RUN rail */
#define F33_NTC_GPIO   17  /* J6.1 external NTC thermistor to GND */

/* NS4168 2.5W I2S Class-D speaker amplifier (U15 -> J7 speaker; no mic on C5.3) */
#define F33_I2S_CK     11  /* U15.3 BCLK */
#define F33_I2S_WS     12  /* U15.2 LRCLK */
#define F33_I2S_D      13  /* U15.4 SDATA */
#define F33_AMP_EN     14  /* U15.1 CTRL (low=shutdown, high=left channel active) */

/* Visionox RM69330 4.01" 192x960 AMOLED + TPS65631W bias (U6 direct to J1; no ARM FET) */
#define F33_TE         20  /* J1.24 TE */
#define F33_IO_EN      21  /* U4.3 RT9193-30GB VIO enable */
#define F33_VCI_EN     23  /* U5.3 RT9193-30GB VCI enable */
#define F33_CTRL       26  /* U6.6 TPS65631W CTRL (BIAS) */
#define F33_RST_IN     27  /* Panel reset, active low */

/* USB Serial/JTAG + TC4056A charger status (U8 open-drain active-low) */
#define F33_DBG_DM     24
#define F33_DBG_DP     25
#define F33_PG_N       28  /* U8.6 !STDBY (low = charge complete / standby) */
#define F33_CHG_N      29  /* U8.7 !CHRG  (low = charging) */

/* Shutdown handshake, straps, UART debug */
#define F33_OFF_OK     33  /* High once P4 shutdown complete -> U3.19 (C6 GPIO14) */
#define F33_BOOT       35
#define F33_STRAP      36
#define F33_P4_TX      37
#define F33_P4_RX      38

/* P4 <-> C6 4-bit SDIO link + spare UART1 */
#define F33_RAD0       45
#define F33_RAD1       46
#define F33_RAD2       47
#define F33_RAD3       48
#define F33_RAD_CLK    49
#define F33_RAD_CMD    50
#define F33_LINK_TX    51
#define F33_LINK_RX    52

/* ESP32-C6-MINI-1-N4 (U3) pins */
#define F33_C6_TP_INT  0   /* U3.12 J1.9 touch wake (EXT1) */
#define F33_C6_P4_EN   1   /* U3.13 Q6->Q4 V33 rail enable */
#define F33_C6_UART_RX 2   /* U3.5 LINK_TX from P4 */
#define F33_C6_UART_TX 3   /* U3.6 LINK_RX to P4 */
#define F33_C6_OFF_OK  14  /* U3.19 OFF_OK from P4 */
