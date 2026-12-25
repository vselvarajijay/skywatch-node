#include "adsb.h"

#include "hardware/uart.h"
#include "pico/stdlib.h"
#include "tusb.h"

#include "pins.h"

#define PORT uart1
#define CDC_ADSB 1
#define RING 4096

static uint8_t ring[RING];
static volatile uint32_t head;
static uint32_t tail, received;
static int step = -1;  // next line of the setup script, or -1 when it is done
static absolute_time_t next_step;

// Sent once after the module starts. The module forgets its baud rate at every restart. These
// come from its datasheet, version 2026-12-14, and have not been run on hardware.
static const char *const SETUP[] = {
    "AT+LOG_LEVEL=SILENT\r\n",
    "AT+RX_ENABLE=,1,0\r\n",  // 1090 MHz on, the other receiver off
    "AT+BAUD_RATE=CONSOLE,921600\r\n",
    "AT+PROTOCOL_OUT=CONSOLE,BEAST\r\n",
};
#define BAUD_STEP 2

static void on_receive(void) {
    while (uart_is_readable(PORT)) {
        ring[head % RING] = (uint8_t)uart_getc(PORT);
        head++;
    }
}

void adsb_init(void) {
    gpio_init(PIN_ADSB_SYNC);
    gpio_init(PIN_ADSB_RST_N);
    gpio_set_dir(PIN_ADSB_SYNC, GPIO_OUT);
    gpio_set_dir(PIN_ADSB_RST_N, GPIO_OUT);
    uart_init(PORT, 115200);
    gpio_set_function(PIN_ADSB_RXD, GPIO_FUNC_UART);
    gpio_set_function(PIN_ADSB_TXD, GPIO_FUNC_UART);
    gpio_pull_up(PIN_ADSB_TXD);
    irq_set_exclusive_handler(UART1_IRQ, on_receive);
    irq_set_enabled(UART1_IRQ, true);
    uart_set_irq_enables(PORT, true, false);
    adsb_restart();
}

static void restart(bool bootloader) {
    gpio_put(PIN_ADSB_RST_N, 0);
    gpio_put(PIN_ADSB_SYNC, bootloader);
    uart_set_baudrate(PORT, 115200);
    busy_wait_ms(5);
    gpio_put(PIN_ADSB_RST_N, 1);
    step = bootloader ? -1 : 0;
    next_step = make_timeout_time_ms(2000);
}

void adsb_restart(void) { restart(false); }
void adsb_bootloader(void) { restart(true); }

void adsb_hold(void) {
    gpio_put(PIN_ADSB_RST_N, 0);
    step = -1;
}

void adsb_set_baud(uint32_t baud) { uart_set_baudrate(PORT, baud); }

uint32_t adsb_bytes(void) { return received; }

void adsb_task(void) {
    if (step >= 0 && time_reached(next_step)) {
        uart_write_blocking(PORT, (const uint8_t *)SETUP[step], strlen(SETUP[step]));
        if (step == BAUD_STEP) {
            uart_tx_wait_blocking(PORT);
            uart_set_baudrate(PORT, 921600);
        }
        step = step + 1 < (int)count_of(SETUP) ? step + 1 : -1;
        next_step = make_timeout_time_ms(200);
    }
    uint32_t waiting = head - tail;
    if (waiting > RING) tail = head - RING, waiting = RING;
    received += waiting;
    if (!tud_cdc_n_connected(CDC_ADSB)) {
        tail += waiting;
    } else {
        uint32_t sent = 0;
        while (sent < waiting && tud_cdc_n_write_available(CDC_ADSB))
            tud_cdc_n_write_char(CDC_ADSB, (char)ring[tail++ % RING]), sent++;
        received -= waiting - sent;
        if (sent) tud_cdc_n_write_flush(CDC_ADSB);
    }
    // Bytes from the computer go to the module, for its own setup tools.
    while (tud_cdc_n_available(CDC_ADSB) && uart_is_writable(PORT) && step < 0)
        uart_putc_raw(PORT, (char)tud_cdc_n_read_char(CDC_ADSB));
}
