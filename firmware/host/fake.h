// Stand-ins for the hardware, for the tests and the simulated receiver.
#pragma once

#include <string>
#include <utility>
#include <vector>

#include "adsbee.h"
#include "voice.h"

namespace skywatch {

// Add the checksum, as the module does.
std::string csbee_line(std::string text);

// Answers setup commands and sends lines like the ADSBee module.
class FakeAdsbee : public AdsbeePort {
public:
    void hold_in_reset(bool hold) override;
    void set_baud(uint32_t baud) override { host_baud_ = baud; }
    void write(std::string_view text) override;

    // What the module sends. Comes out as noise if the baud rates differ.
    void send(const std::string &line);
    // Take everything it has sent.
    std::string output() { return std::exchange(output_, {}); }

    bool reporting() const { return !in_reset_ && baud_ == 921600 && csbee_; }
    uint32_t start_baud = 115200;
    int ignore_commands = 0;  // pretend to miss this many
    std::vector<std::string> commands;

private:
    std::string output_;
    uint32_t baud_ = 115200, host_baud_ = 0;
    bool in_reset_ = true, csbee_ = false;
};

class FakeTuner : public Tuner {
public:
    bool tune(uint32_t frequency_hz) override {
        frequency = frequency_hz;
        tunes++;
        return works;
    }
    void off() override { frequency = 0; }
    void set_low_gain(bool low) override { low_gain = low; }
    bool measure(uint8_t &level_dbuv, uint8_t &snr_db) override {
        level_dbuv = level;
        snr_db = frequency == signal_on ? snr : 0;
        return works;
    }

    uint32_t frequency = 0, signal_on = 0;
    int tunes = 0;
    uint8_t level = 30, snr = 25;
    bool low_gain = false, works = true;
};

}  // namespace skywatch
