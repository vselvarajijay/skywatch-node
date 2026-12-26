// Only the main loop writes diagnostics. UART0 remains exclusively for Skywatch frames.
#include "bench.h"

#include <cinttypes>
#include <cstdio>

#include "driver/usb_serial_jtag.h"
#include "esp_timer.h"
#include "esp_wifi.h"

namespace skywatch::bench {

Counts counts[COUNT];
Fragments fragments;

namespace {

uint32_t sequence, lost;

template <typename... Args>
void record(const char *format, Args... args) {
    char row[180];
    int n = snprintf(row, sizeof row, "T01,%" PRIu32 ",%" PRIu32 ",", sequence++, lost);
    if (n <= 0 || size_t(n) >= sizeof row) {
        ++lost;
        return;
    }
    int length = snprintf(row + n, sizeof row - n, format, args...);
    if (length <= 0 || size_t(n + length) >= sizeof row ||
        usb_serial_jtag_write_bytes(row, n + length, 0) != n + length) ++lost;
}

}  // namespace

void start() {
    usb_serial_jtag_driver_config_t config = {.tx_buffer_size = 8192, .rx_buffer_size = 256};
    ESP_ERROR_CHECK(usb_serial_jtag_driver_install(&config));
}

bool tune(uint8_t requested, uint32_t dwell_ms) {
    int64_t before = esp_timer_get_time();
    esp_err_t set = esp_wifi_set_channel(requested, WIFI_SECOND_CHAN_NONE);
    int64_t after = esp_timer_get_time();
    uint8_t actual = 0;
    wifi_second_chan_t second{};
    esp_err_t read = esp_wifi_get_channel(&actual, &second);
    record("H,%" PRId64 ",%" PRId64 ",%" PRId64 ",%d,%" PRIu32 ",%d,%d,%d\n",
           before, after, esp_timer_get_time(), requested, dwell_ms, set, read, actual);
    return set == ESP_OK && read == ESP_OK && actual == requested;
}

void status(bool bluetooth_ok) {
    wifi_country_t country{};
    wifi_band_mode_t band{};
    int cc = MODE.wifi ? esp_wifi_get_country(&country) : -1;
    int mode = MODE.wifi ? esp_wifi_get_band_mode(&band) : -1;
    uint8_t actual = 0;
    wifi_second_chan_t second{};
    int read = MODE.wifi ? esp_wifi_get_channel(&actual, &second) : -1;
    int64_t now = esp_timer_get_time();
    record("S,%" PRId64 ",%s,%d,%d,%.3s,%d,%d,%d,%d\n", now, SKYWATCH_C5_BENCH,
           bluetooth_ok, cc, country.cc, mode, int(band), read, actual);
    record("F,%" PRId64 ",%" PRIu32 ",%" PRIu32 ",%" PRIu32 ",%" PRIu32 "\n",
           now, fragments.incomplete.load(), fragments.replaced.load(),
           fragments.overflow.load(), fragments.truncated.load());
    for (int i = 0; i < COUNT; ++i) {
        const auto &s = counts[i];
        record("C,%" PRId64 ",%s,%" PRIu32 ",%" PRIu32 ",%" PRIu32 ",%" PRIu32 ",%" PRIu32 "\n",
               now, NAMES[i], s.callbacks.load(), s.payloads.load(), s.queue_drops.load(),
               s.accepted.load(), s.uart_errors.load());
    }
}

void delivered(Event event, Link link, int rssi, bool accepted) {
    Counts &s = counts[event.source];
    if (accepted) ++s.accepted;
    else ++s.uart_errors;
    record("D,%" PRId64 ",%" PRId64 ",%s,%d,%d,%d,%d\n", event.received_us, esp_timer_get_time(),
           NAMES[event.source], int(link), event.counter, rssi, accepted);
}

}  // namespace skywatch::bench
