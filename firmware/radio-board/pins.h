// GPIO numbers. tests/test_firmware.py checks them against hardware/radio-board/parts.json.
#pragma once

#define PIN_STATUS 0
#define PIN_LOW_GAIN 11
#define PIN_SDA 12
#define PIN_SCL 13
#define PIN_I2S_BCLK 14
#define PIN_I2S_FS 15
#define PIN_I2S_DIN 16
#define PIN_RADIO_RST_N 17
#define PIN_ADSB_SYNC 18
#define PIN_ADSB_RST_N 19
#define PIN_ADSB_RXD 20  // into the module
#define PIN_ADSB_TXD 21  // out of the module
#define PIN_PTT_TIMEOUT_S 22
#define PIN_PTT_ON_S 23
#define PIN_PTT_TICK 24
#define PIN_MIC_PWM 25
#define PIN_EAR_ADC 26
