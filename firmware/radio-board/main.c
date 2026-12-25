// Firmware for the Skywatch USB radio board. The board receives only. It appears as a sound card
// (left: tower, right: handheld) and two serial ports (control, ADS-B).
//
// Not yet run on hardware.

#include "hardware/watchdog.h"
#include "pico/stdlib.h"
#include "tusb.h"

#include "adsb.h"
#include "audio.h"
#include "commands.h"
#include "pins.h"
#include "ptt.h"
#include "radio.h"

#define WATCHDOG_MS 100

ptt_t ptt;

// The push-to-talk circuit needs a steady stream of edges on this pin. It is driven only from
// here, never by a timer or PWM peripheral, so the contact opens if this loop stops.
static void ptt_task(void) {
    static absolute_time_t next_edge;
    static bool level;
    bool connected = tud_mounted() && !tud_suspended() && tud_cdc_n_connected(0);
    bool keyed = ptt_update(&ptt, to_ms_since_boot(get_absolute_time()), connected);
    audio_mute_tower(keyed);
    if (!keyed) {
        gpio_put(PIN_PTT_TICK, level = false);
    } else if (time_reached(next_edge)) {
        next_edge = make_timeout_time_us(500);
        gpio_put(PIN_PTT_TICK, level = !level);
    }
}

void service(void) {
    watchdog_update();
    tud_task();
    audio_task();
    adsb_task();
    ptt_task();
}

int main(void) {
    gpio_init(PIN_PTT_TICK);  // low
    gpio_set_dir(PIN_PTT_TICK, GPIO_OUT);
    gpio_init(PIN_PTT_ON_S);
    gpio_init(PIN_PTT_TIMEOUT_S);
    gpio_init(PIN_STATUS);
    gpio_set_dir(PIN_STATUS, GPIO_OUT);
    ptt_init(&ptt);

    audio_init();
    radio_init();
    adsb_init();
    tusb_init();
    watchdog_enable(WATCHDOG_MS, true);

    while (true) {
        service();
        commands_task();
        radio_task();
        // Steady when connected, blinking when a radio chip does not answer.
        bool blink = to_ms_since_boot(get_absolute_time()) % 500 < 250;
        gpio_put(PIN_STATUS, tud_mounted() && (!radio_status()->fault || blink));
    }
}
