#include "commands.h"

#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "hardware/structs/rosc.h"
#include "pico/bootrom.h"
#include "pico/stdlib.h"
#include "tusb.h"

#include "adsb.h"
#include "audio.h"
#include "pins.h"
#include "ptt.h"
#include "radio.h"

#define CDC_CONTROL 0
extern ptt_t ptt;

static void reply(const char *format, ...) {
    char line[160];
    va_list args;
    va_start(args, format);
    int length = vsnprintf(line, sizeof line - 1, format, args);
    va_end(args);
    if (length > (int)sizeof line - 2) length = sizeof line - 2;
    line[length++] = '\n';
    tud_cdc_n_write(CDC_CONTROL, line, (uint32_t)length);
    tud_cdc_n_write_flush(CDC_CONTROL);
}

static uint32_t now_ms(void) { return to_ms_since_boot(get_absolute_time()); }

static uint16_t random_token(void) {
    uint16_t bits = (uint16_t)time_us_32();
    for (int i = 0; i < 16; i++) bits = (uint16_t)(bits << 1 | bits >> 15) ^ rosc_hw->randombit;
    return bits;
}

// "118.025" to kHz, exactly. Returns 0 if it is anything else.
static uint32_t read_khz(const char *text) {
    char *end;
    unsigned long mhz = strtoul(text, &end, 10), khz = 0;
    if (end != text + 3) return 0;
    if (*end == '.') {
        const char *digits = ++end;
        khz = strtoul(digits, &end, 10);
        if (end == digits || end - digits > 3) return 0;
        for (long n = end - digits; n < 3; n++) khz *= 10;
    }
    return *end ? 0 : (uint32_t)(mhz * 1000 + khz);
}

static void show_status(void) {
    const radio_status_t *r = radio_status();
    audio_sync_t a = audio_sync();
    static const char *const states[] = {"idle", "armed", "keyed"};
    reply("ok status khz=%lu level=%u snr=%u gain=%s fault=%s", (unsigned long)r->channel_khz,
          r->level_dbuv, r->snr_db, r->low_gain ? "low" : "high", r->fault ? r->fault : "none");
    reply("ok status audio=%d dropped=%llu adsb_bytes=%lu ptt=%s contact=%d cutoff=%d",
          a.streaming, a.dropped, (unsigned long)adsb_bytes(), states[ptt.state],
          gpio_get(PIN_PTT_ON_S), gpio_get(PIN_PTT_TIMEOUT_S));
}

static bool do_ptt(const char *action, const char *token) {
    if (!strcmp(action, "arm")) {
        uint16_t issued = ptt_arm(&ptt, now_ms(), random_token());
        if (!issued) return false;
        reply("ok ptt token=%u", issued);
    } else if (!strcmp(action, "hold")) {
        return ptt_hold(&ptt, now_ms(), (uint16_t)strtoul(token, NULL, 10));  // no reply if good
    } else if (!strcmp(action, "release")) {
        ptt_release(&ptt, now_ms());
        reply("ok ptt released");
    } else {
        return false;
    }
    return true;
}

static bool run(char *line) {
    const char *word = strtok(line, " "), *a = strtok(NULL, " "), *b = strtok(NULL, " ");
    if (!word) return true;
    if (!a) a = "";
    if (!b) b = "";
    if (!strcmp(word, "ptt")) return do_ptt(a, b);
    if (!strcmp(word, "status")) {
        show_status();
        return true;
    }
    if (!strcmp(word, "tune")) {
        uint32_t khz = read_khz(a);
        if (!khz || !radio_tune(khz)) return false;
    } else if (!strcmp(word, "measure")) {
        if (!radio_measure()) return false;
        const radio_status_t *r = radio_status();
        reply("ok measure khz=%lu level=%u snr=%u gain=%s", (unsigned long)r->channel_khz,
              r->level_dbuv, r->snr_db, r->low_gain ? "low" : "high");
        return true;
    } else if (!strcmp(word, "gain")) {
        if (!strcmp(a, "auto")) radio_set_gain(GAIN_AUTO);
        else if (!strcmp(a, "high")) radio_set_gain(GAIN_HIGH);
        else if (!strcmp(a, "low")) radio_set_gain(GAIN_LOW);
        else return false;
    } else if (!strcmp(word, "off")) {
        radio_off();
    } else if (!strcmp(word, "adsb")) {
        if (!strcmp(a, "restart")) adsb_restart();
        else if (!strcmp(a, "hold")) adsb_hold();
        else if (!strcmp(a, "bootloader")) adsb_bootloader();
        else if (!strcmp(a, "baud") && atoi(b) >= 9600) adsb_set_baud((uint32_t)atoi(b));
        else return false;
    } else if (!strcmp(word, "bootsel")) {
        ptt_release(&ptt, now_ms());
        reset_usb_boot(0, 0);
    } else {
        return false;
    }
    reply("ok %s", word);
    return true;
}

void commands_task(void) {
    static char line[64];
    static size_t length;
    static absolute_time_t next_sync;

    while (tud_cdc_n_available(CDC_CONTROL)) {
        int c = tud_cdc_n_read_char(CDC_CONTROL);
        if (c == '\n' || c == '\r') {
            line[length < sizeof line ? length : 0] = 0;
            bool too_long = length >= sizeof line;
            length = 0;
            if (too_long || !run(line)) reply("error");
        } else if (length < sizeof line) {
            line[length++] = (char)c;
        }
    }
    if (tud_cdc_n_connected(CDC_CONTROL) && time_reached(next_sync)) {
        next_sync = make_timeout_time_ms(1000);
        audio_sync_t a = audio_sync();
        if (a.streaming && a.time_us)
            reply("sync us=%llu now=%llu frames=%llu dropped=%llu", a.time_us, time_us_64(),
                  a.frames, a.dropped);
    }
}
