// The main chip, an ESP32-S3. Reads the aircraft module, the drone chip and the airband
// receiver, and passes what they hear to a computer over USB and to phones. Phones connect to the
// drone chip, as only one radio may use 2.4 GHz: this chip never starts its own.
#include "driver/gpio.h"
#include "driver/uart.h"
#include "driver/usb_serial_jtag.h"
#include "esp_log.h"
#include "esp_task_wdt.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nvs_flash.h"

#include "framing.h"
#include "phone_link.h"
#include "pins.h"
#include "radio.h"

using namespace skywatch;

namespace {

constexpr uart_port_t DRONE_PORT = UART_NUM_1, ADSB_PORT = UART_NUM_2;
constexpr uint32_t DRONE_BAUD = 921600;
constexpr uint32_t PROGRAM_BAUD = 115200;     // what the drone chip's ROM starts with
constexpr uint32_t PROGRAM_IDLE_MS = 10000;   // leave programming mode after this much silence
constexpr size_t USB_CLIENT = 0;

uint32_t now_ms() { return uint32_t(esp_timer_get_time() / 1000); }

void set_up_output(gpio_num_t pin, int level) {
    gpio_set_level(pin, level);
    ESP_ERROR_CHECK(gpio_set_direction(pin, GPIO_MODE_OUTPUT));
    gpio_set_level(pin, level);
}

void set_up_pins() {
    set_up_output(PIN_C5_EN, 0);  // the board holds the drone chip in reset until we drive this
    set_up_output(PIN_C5_BOOT_N, 1);
    set_up_output(PIN_ADSB_RST_N, 0);
    set_up_output(PIN_ADSB_SYNC, 0);  // high during reset would start the module's bootloader
    set_up_output(PIN_RADIO_RST_N, 0);
    set_up_output(PIN_LOW_GAIN, 0);
    for (gpio_num_t led : {PIN_LED1, PIN_LED2, PIN_LED3, PIN_LED4}) {
        gpio_reset_pin(led);
        set_up_output(led, 0);
    }
    gpio_reset_pin(PIN_BUTTON_N);  // leaves the pull-up on
    ESP_ERROR_CHECK(gpio_set_direction(PIN_BUTTON_N, GPIO_MODE_INPUT));
}

void set_up_uart(uart_port_t port, uint32_t baud, gpio_num_t tx, gpio_num_t rx, int waiting = 0) {
    uart_config_t config = {};
    config.baud_rate = int(baud);
    config.data_bits = UART_DATA_8_BITS;
    config.source_clk = UART_SCLK_DEFAULT;
    ESP_ERROR_CHECK(uart_driver_install(port, 8192, waiting, 0, nullptr, 0));
    ESP_ERROR_CHECK(uart_param_config(port, &config));
    ESP_ERROR_CHECK(uart_set_pin(port, tx, rx, -1, -1));
}

class AdsbeeUart : public AdsbeePort {
public:
    void hold_in_reset(bool hold) override { gpio_set_level(PIN_ADSB_RST_N, !hold); }
    void set_baud(uint32_t baud) override {
        uart_wait_tx_done(ADSB_PORT, pdMS_TO_TICKS(20));
        uart_set_baudrate(ADSB_PORT, baud);
    }
    void write(std::string_view text) override {
        uart_write_bytes(ADSB_PORT, text.data(), text.size());
    }
};

// --- Drone chip --------------------------------------------------------------

void restart_drone_chip(bool bootloader) {
    gpio_set_level(PIN_C5_EN, 0);
    gpio_set_level(PIN_C5_BOOT_N, !bootloader);
    vTaskDelay(pdMS_TO_TICKS(50));
    gpio_set_level(PIN_C5_EN, 1);
    vTaskDelay(pdMS_TO_TICKS(100));  // it reads the boot pin when it starts
    gpio_set_level(PIN_C5_BOOT_N, 1);
}

// Start the drone chip's bootloader and join its serial port to USB, for esptool.
void program_drone_chip() {
    uart_wait_tx_done(DRONE_PORT, pdMS_TO_TICKS(100));
    uart_set_baudrate(DRONE_PORT, PROGRAM_BAUD);
    restart_drone_chip(true);
    uart_flush_input(DRONE_PORT);
    uint8_t buffer[256];
    for (uint32_t last = now_ms(); now_ms() - last < PROGRAM_IDLE_MS;) {
        esp_task_wdt_reset();
        int size = usb_serial_jtag_read_bytes(buffer, sizeof buffer, pdMS_TO_TICKS(2));
        if (size > 0) {
            uart_write_bytes(DRONE_PORT, buffer, size_t(size));
            last = now_ms();
        }
        size = uart_read_bytes(DRONE_PORT, buffer, sizeof buffer, 0);
        if (size > 0) usb_serial_jtag_write_bytes(buffer, size_t(size), pdMS_TO_TICKS(100));
    }
    uart_set_baudrate(DRONE_PORT, DRONE_BAUD);
    restart_drone_chip(false);
}

void send_to_phones(PhoneLink &phones) {
    size_t space;
    MessageBuffer buffer;
    std::array<uint8_t, MAX_FRAME> frame;
    while (uart_get_tx_buffer_free_size(DRONE_PORT, &space) == ESP_OK && space > 2 * MAX_FRAME) {
        Bytes message = phones.next(buffer, now_ms());
        if (message.empty()) return;
        Bytes framed = encode_frame(message, frame);
        uart_write_bytes(DRONE_PORT, framed.data(), framed.size());
    }
}

// --- USB ---------------------------------------------------------------------

class Usb {
public:
    void run(Receiver &receiver) {
        Outbox &outbox = receiver.outbox(USB_CLIENT);
        if (!usb_serial_jtag_is_connected()) {
            if (connected_) outbox.reset();
            connected_ = false;
            waiting_ = 0;
            return;
        }
        connected_ = true;
        uint8_t in[128];
        int got = usb_serial_jtag_read_bytes(in, sizeof in, 0);
        for (int i = 0; i < got; i++) {
            Bytes message = reader_.take(in[i]);
            if (!message.empty()) receiver.on_command(USB_CLIENT, message);
        }
        while (true) {
            if (waiting_ == 0) {
                MessageBuffer message;
                size_t size = outbox.pull_one(message);
                if (size == 0) return;
                waiting_ = encode_frame(Bytes(message).first(size), frame_).size();
            }
            // All or nothing, so a frame is never cut.
            if (usb_serial_jtag_write_bytes(frame_.data(), waiting_, 0) == 0) return;
            waiting_ = 0;
        }
    }
    // Send what is left before the port is used for something else.
    void flush(Receiver &receiver) {
        run(receiver);
        usb_serial_jtag_wait_tx_done(pdMS_TO_TICKS(100));
    }

private:
    FrameReader reader_;
    std::array<uint8_t, MAX_FRAME> frame_;
    size_t waiting_ = 0;
    bool connected_ = false;
};

// --- Lights and button -------------------------------------------------------

class Lights {
public:
    void run(const Receiver &receiver, bool all_well, bool phone, uint32_t now) {
        bool pressed = gpio_get_level(PIN_BUTTON_N) == 0;
        if (pressed != pressed_ && now - changed_ms_ > 30) {
            pressed_ = pressed;
            changed_ms_ = now;
            if (pressed) on_ = !on_;  // the button switches the lights off for the night
        }
        bool blink = now / 500 % 2;
        gpio_set_level(PIN_LED1, on_ && (all_well || blink));
        gpio_set_level(PIN_LED2, on_ && phone);
        gpio_set_level(PIN_LED3, on_ && receiver.aircraft_lately(now));
        gpio_set_level(PIN_LED4, on_ && receiver.drone_lately(now));
    }

private:
    bool on_ = true, pressed_ = false;
    uint32_t changed_ms_ = 0;
};

}  // namespace

extern "C" void app_main() {
    set_up_pins();
    esp_err_t error = nvs_flash_init();
    if (error == ESP_ERR_NVS_NO_FREE_PAGES || error == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ESP_ERROR_CHECK(nvs_flash_init());
    }
    usb_serial_jtag_driver_config_t usb_config = {.tx_buffer_size = 8192, .rx_buffer_size = 1024};
    ESP_ERROR_CHECK(usb_serial_jtag_driver_install(&usb_config));
    set_up_uart(ADSB_PORT, 115200, PIN_ADSB_RXD, PIN_ADSB_TXD);
    set_up_uart(DRONE_PORT, DRONE_BAUD, PIN_C5_RXD, PIN_C5_TXD, 4096);
    radio::start();

    static AdsbeeUart adsbee_uart;
    static Adsbee adsbee(adsbee_uart);
    static Receiver receiver(radio::port(), Hello{.hardware_revision = 'D'});
    static PhoneLink phones(receiver);
    static FrameReader drone_reader;
    static Usb usb;
    Lights lights;
    adsbee.start(now_ms());
    restart_drone_chip(false);
    receiver.drone_chip_restarted(now_ms());

    ESP_ERROR_CHECK(esp_task_wdt_add(nullptr));
    static uint8_t buffer[512];
    while (true) {
        esp_task_wdt_reset();
        uint32_t now = now_ms();
        for (int size; (size = uart_read_bytes(ADSB_PORT, buffer, sizeof buffer, 0)) > 0;)
            for (int i = 0; i < size; i++)
                if (adsbee.take(char(buffer[i]), now)) receiver.on_aircraft(adsbee.report(), now);
        adsbee.tick(now);

        for (int size; (size = uart_read_bytes(DRONE_PORT, buffer, sizeof buffer, 0)) > 0;)
            for (int i = 0; i < size; i++) {
                Bytes message = drone_reader.take(buffer[i]);
                if (!message.empty() && !phones.take(message, now))
                    receiver.on_drone_chip(message, now);
            }
        if (!receiver.drone_chip_ok(now)) {
            ESP_LOGE("main", "the drone chip went silent");
            restart_drone_chip(false);
            phones.reset();
            receiver.drone_chip_restarted(now_ms());
        }

        Audio audio;
        while (radio::take_audio(audio)) receiver.on_audio(audio);
        receiver.tick(now, adsbee.health());
        usb.run(receiver);
        send_to_phones(phones);
        if (receiver.take_programming_request()) {
            usb.flush(receiver);
            program_drone_chip();
            phones.reset();
            receiver.drone_chip_restarted(now_ms());
        }
        bool all_well = adsbee.health() != Health::FAULT && receiver.drones() != Health::FAULT &&
                        radio::port().health() != Health::FAULT;
        lights.run(receiver, all_well, phones.connected(), now);
        vTaskDelay(pdMS_TO_TICKS(5) ? pdMS_TO_TICKS(5) : 1);
    }
}
