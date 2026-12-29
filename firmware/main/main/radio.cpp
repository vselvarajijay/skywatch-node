#include "radio.h"

#include "driver/gpio.h"
#include "driver/i2c_master.h"
#include "driver/i2s_std.h"
#include "esp_log.h"
#include "esp_task_wdt.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "freertos/task.h"

#include "audio.h"
#include "pins.h"
#include "si5351.h"
#include "voice.h"

using namespace skywatch;

namespace radio {

namespace {

constexpr uint32_t IF_HZ = 21400000;
constexpr uint8_t SI4732 = 0x11;  // with its SEN pin low
constexpr int BUS_TIMEOUT_MS = 20;
constexpr uint32_t SAMPLE_RATE = 48000;
constexpr size_t FRAMES = 480;  // 10 ms

uint32_t now_ms() { return uint32_t(esp_timer_get_time() / 1000); }

void pause_ms(uint32_t ms) { vTaskDelay(pdMS_TO_TICKS(ms) + 1); }

class Radio : public Tuner {
public:
    void begin() {
        i2c_master_bus_config_t bus = {};
        bus.i2c_port = I2C_NUM_0;
        bus.sda_io_num = PIN_SDA;
        bus.scl_io_num = PIN_SCL;
        bus.clk_source = I2C_CLK_SRC_DEFAULT;
        bus.glitch_ignore_cnt = 7;
        i2c_master_bus_handle_t handle;
        ESP_ERROR_CHECK(i2c_new_master_bus(&bus, &handle));
        i2c_device_config_t device = {};
        device.scl_speed_hz = 100000;  // the pull-ups are too weak for 400 kHz
        device.device_address = si5351::ADDRESS;
        ESP_ERROR_CHECK(i2c_master_bus_add_device(handle, &device, &clock_));
        device.device_address = SI4732;
        ESP_ERROR_CHECK(i2c_master_bus_add_device(handle, &device, &chip_));
    }

    // Changing the channel only moves the clock. The receiver chip stays on 21.4 MHz.
    bool tune(uint32_t frequency_hz) override {
        if (!running_ && !start_clock()) return failed("clock chip");
        if (!tune_clock(frequency_hz + IF_HZ)) return failed("clock chip");
        if (!running_ && !start_chip()) return failed("receiver chip");
        running_ = true;
        return true;
    }

    void off() override {
        running_ = false;
        gpio_set_level(PIN_RADIO_RST_N, 0);
        write(clock_, &si5351::ALL_OFF, 2);
    }

    void set_low_gain(bool low) override { gpio_set_level(PIN_LOW_GAIN, low); }

    bool measure(uint8_t &level_dbuv, uint8_t &snr_db) override {
        uint8_t answer[6];
        if (!command({0x43, 0}) || !read(chip_, answer, 6)) return failed("receiver chip");
        level_dbuv = answer[4];
        snr_db = answer[5];
        return true;
    }

private:
    bool failed(const char *what) {
        ESP_LOGE("radio", "no answer from the %s", what);
        off();
        return false;
    }

    static bool write(i2c_master_dev_handle_t device, const void *data, size_t size) {
        auto *bytes = static_cast<const uint8_t *>(data);
        return i2c_master_transmit(device, bytes, size, BUS_TIMEOUT_MS) == ESP_OK;
    }
    static bool read(i2c_master_dev_handle_t device, uint8_t *data, size_t size) {
        return i2c_master_receive(device, data, size, BUS_TIMEOUT_MS) == ESP_OK;
    }

    // Wait until these bits of the clock chip's status are clear.
    bool clock_ready(uint8_t bits) {
        for (int tries = 0; tries < 20; tries++) {
            if (tries) pause_ms(5);
            uint8_t status = 0;
            if (write(clock_, &si5351::STATUS, 1) && read(clock_, &status, 1) && !(status & bits))
                return true;
        }
        return false;
    }

    template <size_t N> bool write_clock(const std::array<si5351::Write, N> &writes) {
        for (const auto &w : writes)
            if (!write(clock_, &w, 2)) return false;
        return true;
    }

    bool start_clock() {
        return clock_ready(si5351::STARTING) && write_clock(si5351::setup()) &&
               clock_ready(si5351::UNLOCKED_B);
    }

    bool tune_clock(uint32_t oscillator_hz) {
        return write_clock(si5351::tune(oscillator_hz)) && clock_ready(si5351::UNLOCKED_A) &&
               write(clock_, &si5351::MIXER_ON, 2);
    }

    // Send a command and wait until the chip is ready for the next. Commands: Skyworks AN332.
    bool command(std::initializer_list<uint8_t> bytes) {
        if (!write(chip_, bytes.begin(), bytes.size())) return false;
        for (int tries = 0; tries < 100; tries++) {
            uint8_t answer = 0;
            if (read(chip_, &answer, 1)) {
                if (answer & 0x40) return false;  // it rejected the command
                if (answer & 0x80) return true;
            }
            pause_ms(1);
        }
        return false;
    }

    bool set(uint16_t property, uint16_t value) {
        return command({0x12, 0, uint8_t(property >> 8), uint8_t(property), uint8_t(value >> 8),
                        uint8_t(value)});
    }

    // Start the receiver chip in AM mode on the intermediate frequency.
    bool start_chip() {
        gpio_set_level(PIN_RADIO_RST_N, 0);
        pause_ms(10);
        gpio_set_level(PIN_RADIO_RST_N, 1);
        pause_ms(10);
        if (!command({0x01, 0x01, 0x0B})) return false;  // AM, external clock, digital audio
        // GPO1 and GPO2 choose the bus type during reset. Drive both low afterwards.
        if (!command({0x81, 0}) || !command({0x80, 0x06})) return false;
        constexpr uint16_t PROPERTIES[][2] = {
            {0x0102, 0},      // I2S, 16 bits
            {0x0201, 32768},  // reference clock, Hz
            {0x0202, 1},      // not divided
            {0x3102, 0},      // 6 kHz audio filter, the widest
            {0x4000, 63},     // full volume
        };
        for (const auto &[property, value] : PROPERTIES)
            if (!set(property, value)) return false;
        pause_ms(500);  // AN332, before the first tune
        constexpr uint16_t IF_KHZ = IF_HZ / 1000;
        if (!command({0x40, 0, IF_KHZ >> 8, IF_KHZ & 0xFF, 0, 1})) return false;
        for (int tries = 0; tries < 200; tries++) {
            pause_ms(5);
            uint8_t answer = 0;
            if (!command({0x14}) || !read(chip_, &answer, 1)) return false;
            if (answer & 0x01) return set(0x0104, SAMPLE_RATE);  // the audio clocks already run
        }
        return false;
    }

    i2c_master_dev_handle_t clock_ = nullptr, chip_ = nullptr;
    bool running_ = false;
};

// What the main task sees of the voice task.
class Port : public VoicePort {
public:
    void begin() {
        commands_ = xQueueCreate(8, sizeof(Command));
        lock_ = xSemaphoreCreateMutex();
    }
    // OK means that the command will be carried out. The next Voice message shows the outcome.
    Code command(const Command &c) override {
        Code code = VoiceControl::check(c);
        if (code == Code::OK && !xQueueSend(commands_, &c, 0)) code = Code::NOT_ALLOWED;
        return code;
    }
    Voice voice() override {
        xSemaphoreTake(lock_, portMAX_DELAY);
        Voice copy = voice_;
        xSemaphoreGive(lock_);
        return copy;
    }
    Health health() override {
        xSemaphoreTake(lock_, portMAX_DELAY);
        Health copy = health_;
        xSemaphoreGive(lock_);
        return copy;
    }

    bool next(Command &c) { return xQueueReceive(commands_, &c, 0); }
    void publish(const VoiceControl &control) {
        xSemaphoreTake(lock_, portMAX_DELAY);
        voice_ = control.voice();
        health_ = control.health();
        xSemaphoreGive(lock_);
    }

private:
    QueueHandle_t commands_;
    SemaphoreHandle_t lock_;
    Voice voice_;
    Health health_ = Health::OFF;
};

Radio tuner;
Port the_port;
QueueHandle_t audio_queue;
i2s_chan_handle_t sound;

void start_sound() {
    i2s_chan_config_t channel = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_0, I2S_ROLE_MASTER);
    ESP_ERROR_CHECK(i2s_new_channel(&channel, nullptr, &sound));
    i2s_std_config_t config = {
        .clk_cfg = I2S_STD_CLK_DEFAULT_CONFIG(SAMPLE_RATE),
        .slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_MONO),
        .gpio_cfg = {.mclk = I2S_GPIO_UNUSED,
                     .bclk = PIN_I2S_BCLK,
                     .ws = PIN_I2S_FS,
                     .dout = I2S_GPIO_UNUSED,
                     .din = PIN_I2S_DIN,
                     .invert_flags = {}},
    };
    ESP_ERROR_CHECK(i2s_channel_init_std_mode(sound, &config));
    // Slow edges: harmonics of the 3.072 MHz clock land in the airband.
    ESP_ERROR_CHECK(gpio_set_drive_capability(PIN_I2S_BCLK, GPIO_DRIVE_CAP_0));
    ESP_ERROR_CHECK(gpio_set_drive_capability(PIN_I2S_FS, GPIO_DRIVE_CAP_0));
    ESP_ERROR_CHECK(i2s_channel_enable(sound));
}

void run(void *) {
    ESP_ERROR_CHECK(esp_task_wdt_add(nullptr));
    static VoiceControl control(tuner);
    static Decimator decimator;
    static AdpcmEncoder encoder;
    static int32_t frames[FRAMES];
    static std::array<int16_t, AUDIO_SAMPLES> block;
    size_t block_size = 0;
    uint32_t next_tick = 0;
    while (true) {
        esp_task_wdt_reset();
        Command command;
        while (the_port.next(command)) control.apply(command, now_ms());
        if (int32_t(now_ms() - next_tick) >= 0) {
            next_tick = now_ms() + VoiceControl::PERIOD_MS;
            control.tick(now_ms());
            the_port.publish(control);
        }
        size_t size = 0;
        if (i2s_channel_read(sound, frames, sizeof frames, &size, 100) != ESP_OK) continue;
        for (size_t i = 0; i < size / sizeof frames[0]; i++) {
            int16_t sample;
            if (!decimator.take(int16_t(frames[i] >> 16), sample)) continue;
            block[block_size++] = sample;
            if (block_size < block.size()) continue;
            block_size = 0;
            if (!control.open()) continue;
            Audio audio;
            encoder.encode(block, audio);
            xQueueSend(audio_queue, &audio, 0);
        }
    }
}

}  // namespace

void start() {
    the_port.begin();
    audio_queue = xQueueCreate(8, sizeof(Audio));
    tuner.begin();
    start_sound();
    xTaskCreatePinnedToCore(run, "voice", 6144, nullptr, 6, nullptr, 1);
}

VoicePort &port() { return the_port; }

bool take_audio(Audio &audio) { return xQueueReceive(audio_queue, &audio, 0); }

}  // namespace radio
