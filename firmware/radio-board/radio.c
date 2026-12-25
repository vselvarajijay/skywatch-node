#include "radio.h"

#include "hardware/i2c.h"
#include "pico/stdlib.h"

#include "pins.h"
#include "si5351.h"

#define SI4732 0x11  // with SEN low
#define BUS i2c0
#define BUS_TIMEOUT_US 2000

static radio_status_t status;
static gain_mode_t gain_mode;
static absolute_time_t next_check;
static uint8_t weak_checks;

static void pause_ms(uint32_t ms) {
    for (absolute_time_t end = make_timeout_time_ms(ms); !time_reached(end);) service();
}

static bool fail(const char *what) {
    status.fault = what;
    status.channel_khz = 0;
    gpio_put(PIN_RADIO_RST_N, 0);
    return false;
}

static bool bus_write(uint8_t address, const uint8_t *data, size_t count) {
    return i2c_write_timeout_us(BUS, address, data, count, false, BUS_TIMEOUT_US) == (int)count;
}

static bool chip_wait(uint8_t flag) {
    for (absolute_time_t end = make_timeout_time_ms(500); !time_reached(end); service()) {
        uint8_t answer;
        if (i2c_read_timeout_us(BUS, SI4732, &answer, 1, false, BUS_TIMEOUT_US) != 1) continue;
        if (answer & 0x40) return false;  // it rejected the command
        if (answer & flag) return true;
    }
    return false;
}

static bool chip(const uint8_t *command, size_t count) {
    return bus_write(SI4732, command, count) && chip_wait(0x80);
}
#define CHIP(...) chip((const uint8_t[]){__VA_ARGS__}, sizeof((const uint8_t[]){__VA_ARGS__}))

static bool chip_set(uint16_t property, uint16_t value) {
    return CHIP(0x12, 0, property >> 8, property & 0xFF, value >> 8, value & 0xFF);
}

static void set_low_gain(bool on) {
    status.low_gain = on;
    gpio_put(PIN_LOW_GAIN, on);
}

void radio_init(void) {
    const uint outputs[] = {PIN_RADIO_RST_N, PIN_LOW_GAIN};
    for (uint i = 0; i < count_of(outputs); i++) {
        gpio_init(outputs[i]);
        gpio_put(outputs[i], 0);
        gpio_set_dir(outputs[i], GPIO_OUT);
    }
    i2c_init(BUS, 400000);
    gpio_set_function(PIN_SDA, GPIO_FUNC_I2C);
    gpio_set_function(PIN_SCL, GPIO_FUNC_I2C);
}

static bool start_clock(uint32_t oscillator_hz) {
    const uint8_t status_register = SI5351_STATUS;
    uint8_t answer = 0x80;
    for (absolute_time_t end = make_timeout_time_ms(100); answer & 0x80; service()) {
        if (time_reached(end)) return false;
        if (!bus_write(SI5351_ADDRESS, &status_register, 1) ||
            i2c_read_timeout_us(BUS, SI5351_ADDRESS, &answer, 1, false, BUS_TIMEOUT_US) != 1)
            answer = 0x80;
    }
    si5351_write_t writes[SI5351_WRITES];
    size_t count = si5351_setup(oscillator_hz, writes);
    for (size_t i = 0; i < count; i++)
        if (!bus_write(SI5351_ADDRESS, (const uint8_t *)&writes[i], 2)) return false;
    return true;
}

// Start the receiver chip in AM mode on the intermediate frequency. Commands: Skyworks AN332.
static bool start_chip(void) {
    gpio_put(PIN_RADIO_RST_N, 0);
    pause_ms(10);
    gpio_put(PIN_RADIO_RST_N, 1);
    pause_ms(10);
    if (!CHIP(0x01, 0x01, 0x0B)) return false;  // AM, external clock, digital audio
    // GPO1 and GPO2 set the bus type during reset. Drive both low afterwards, not floating.
    if (!CHIP(0x81, 0) || !CHIP(0x80, 0x06)) return false;
    const uint16_t properties[][2] = {
        {0x0102, 0},      // I2S, 16 bits
        {0x0201, 32768},  // reference clock, Hz
        {0x0202, 1},      // not divided
        {0x3102, 0},      // 6 kHz audio filter, the widest
        {0x4000, 63},     // full volume
    };
    for (uint i = 0; i < count_of(properties); i++)
        if (!chip_set(properties[i][0], properties[i][1])) return false;
    pause_ms(500);  // AN332, before the first tune
    if (!CHIP(0x40, 0, IF_KHZ >> 8, IF_KHZ & 0xFF, 0, 1)) return false;
    bool tuned = false;
    for (absolute_time_t end = make_timeout_time_ms(1000); !tuned; pause_ms(5)) {
        uint8_t answer;
        if (time_reached(end) || !CHIP(0x14)) return false;
        tuned = i2c_read_timeout_us(BUS, SI4732, &answer, 1, false, BUS_TIMEOUT_US) == 1 &&
                answer & 0x01;
    }
    return chip_set(0x0104, 48000);  // the audio clocks already run
}

bool radio_tune(uint32_t channel_khz) {
    if (channel_khz < BAND_LOW_KHZ || channel_khz > BAND_HIGH_KHZ) return false;
    bool running = status.channel_khz != 0;
    // The mixer's output is the oscillator minus the channel.
    if (!start_clock((channel_khz + IF_KHZ) * 1000)) return fail("clock chip");
    if (!running) {
        pause_ms(10);
        if (!start_chip()) return fail("receiver chip");
    }
    status.channel_khz = channel_khz;
    status.fault = NULL;
    weak_checks = 0;
    set_low_gain(gain_mode == GAIN_LOW);
    return true;
}

void radio_off(void) {
    gpio_put(PIN_RADIO_RST_N, 0);
    const si5351_write_t off = SI5351_ALL_OFF;
    bus_write(SI5351_ADDRESS, (const uint8_t *)&off, 2);
    status.channel_khz = 0;
    set_low_gain(false);
}

void radio_set_gain(gain_mode_t mode) {
    gain_mode = mode;
    weak_checks = 0;
    set_low_gain(mode == GAIN_LOW);
}

bool radio_measure(void) {
    uint8_t answer[6];
    if (!status.channel_khz) return false;
    if (!CHIP(0x43, 0) ||
        i2c_read_timeout_us(BUS, SI4732, answer, 6, false, BUS_TIMEOUT_US) != 6)
        return fail("receiver chip");
    status.level_dbuv = answer[4];
    status.snr_db = answer[5];
    return true;
}

void radio_task(void) {
    if (!status.channel_khz || !time_reached(next_check)) return;
    next_check = make_timeout_time_ms(100);
    if (!radio_measure() || gain_mode != GAIN_AUTO) return;
    weak_checks = status.low_gain && status.level_dbuv < RADIO_WEAK ? weak_checks + 1 : 0;
    if ((!status.low_gain && status.level_dbuv >= RADIO_STRONG) || weak_checks >= 5) {
        weak_checks = 0;
        set_low_gain(!status.low_gain);
    }
}

const radio_status_t *radio_status(void) { return &status; }
