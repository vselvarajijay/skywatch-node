// What each pin of the main chip does. tests/test_firmware_pins.py checks this against
// hardware/parts.json.
#pragma once

#include "driver/gpio.h"

constexpr gpio_num_t PIN_LED4 = GPIO_NUM_3;
constexpr gpio_num_t PIN_I2S_BCLK = GPIO_NUM_4;
constexpr gpio_num_t PIN_I2S_FS = GPIO_NUM_5;
constexpr gpio_num_t PIN_I2S_DIN = GPIO_NUM_6;
constexpr gpio_num_t PIN_RADIO_RST_N = GPIO_NUM_7;
constexpr gpio_num_t PIN_SDA = GPIO_NUM_8;
constexpr gpio_num_t PIN_SCL = GPIO_NUM_9;
constexpr gpio_num_t PIN_C5_RXD = GPIO_NUM_10;  // named after the other chip's pin: we send here
constexpr gpio_num_t PIN_C5_TXD = GPIO_NUM_11;
constexpr gpio_num_t PIN_C5_EN = GPIO_NUM_12;
constexpr gpio_num_t PIN_C5_BOOT_N = GPIO_NUM_13;
constexpr gpio_num_t PIN_LOW_GAIN = GPIO_NUM_15;
constexpr gpio_num_t PIN_ADSB_RST_N = GPIO_NUM_16;
constexpr gpio_num_t PIN_ADSB_RXD = GPIO_NUM_17;  // the module's pin: we send here
constexpr gpio_num_t PIN_ADSB_TXD = GPIO_NUM_18;
constexpr gpio_num_t PIN_ADSB_SYNC = GPIO_NUM_21;
constexpr gpio_num_t PIN_BUTTON_N = GPIO_NUM_39;
constexpr gpio_num_t PIN_LED1 = GPIO_NUM_42;
constexpr gpio_num_t PIN_LED2 = GPIO_NUM_47;
constexpr gpio_num_t PIN_LED3 = GPIO_NUM_48;
