// The airband receiver: clock chip, receiver chip and gain switch. Receive only.
#pragma once

#include <stdbool.h>
#include <stdint.h>

#define BAND_LOW_KHZ 118000
#define BAND_HIGH_KHZ 137000
#define IF_KHZ 21400

// Levels the receiver chip reports, in dBµV, calculated by scripts/radio_budget.py.
#define RADIO_STRONG 98
#define RADIO_WEAK 62

typedef enum { GAIN_AUTO, GAIN_HIGH, GAIN_LOW } gain_mode_t;

typedef struct {
    uint32_t channel_khz;  // 0 when off
    uint8_t level_dbuv, snr_db;
    bool low_gain;
    const char *fault;  // NULL if the receiver answers
} radio_status_t;

void radio_init(void);
bool radio_tune(uint32_t channel_khz);
void radio_off(void);
void radio_set_gain(gain_mode_t mode);
bool radio_measure(void);  // read level and signal-to-noise now
void radio_task(void);
const radio_status_t *radio_status(void);
// Keeps audio, ADS-B, USB and push-to-talk going while the radio waits. Defined in main.c.
void service(void);
