// Decides what the airband receiver listens to: one channel or a scan, its gain and squelch.
#pragma once

#include "protocol.h"

namespace skywatch {

constexpr uint32_t BAND_LOW_HZ = 118000000, BAND_HIGH_HZ = 137000000;
constexpr uint8_t DEFAULT_SQUELCH_DB = 8;

// Levels the receiver chip reports, in dBuV, at which the gain changes. Calculated by
// scripts/radio_budget.py, not measured.
constexpr uint8_t STRONG_DBUV = 98, WEAK_DBUV = 62;

// The clock chip, the receiver chip and the gain switch.
class Tuner {
public:
    virtual ~Tuner() = default;
    virtual bool tune(uint32_t frequency_hz) = 0;
    virtual void off() = 0;
    virtual void set_low_gain(bool low) = 0;
    virtual bool measure(uint8_t &level_dbuv, uint8_t &snr_db) = 0;
};

class VoiceControl {
public:
    static constexpr uint32_t PERIOD_MS = 50;  // how often to call tick()

    explicit VoiceControl(Tuner &tuner) : tuner_(tuner) {}

    // Whether apply() will accept a command. Tuning takes most of a second when the receiver
    // chip has to start, so the caller can answer first and apply later.
    static Code check(const Command &command);
    Code apply(const Command &command, uint32_t now_ms);

    void tick(uint32_t now_ms);
    bool open() const { return open_; }  // whether to send sound
    Voice voice() const;
    Health health() const;

private:
    void start(std::span<const uint32_t> frequencies, uint32_t now_ms);
    void stop();
    void go_to(size_t index, uint32_t now_ms);
    void use_low_gain(bool low);

    Tuner &tuner_;
    std::array<uint32_t, 16> frequencies_{};
    size_t count_ = 0, index_ = 0;
    uint32_t tuned_ms_ = 0, signal_ms_ = 0;
    uint8_t squelch_db_ = DEFAULT_SQUELCH_DB, level_dbuv_ = 0, snr_db_ = 0;
    Gain gain_ = Gain::AUTO;
    int weak_checks_ = 0;
    bool low_gain_ = false, open_ = false, fault_ = false;
};

}  // namespace skywatch
