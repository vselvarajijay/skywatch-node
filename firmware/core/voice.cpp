#include "voice.h"

namespace skywatch {

namespace {

// Estimates, to be set on hardware.
constexpr uint32_t SETTLE_MS = 100;    // after tuning, before the level means anything
constexpr uint32_t HANG_MS = 500;      // stay open this long after the signal ends
constexpr uint32_t REPLY_MS = 3000;    // a scan waits this long for an answer
constexpr uint32_t RETRY_MS = 2000;    // after a fault
constexpr uint8_t HYSTERESIS_DB = 3;
constexpr int WEAK_CHECKS = 10;

bool in_band(uint32_t f) { return f >= BAND_LOW_HZ && f <= BAND_HIGH_HZ; }

}  // namespace

void VoiceControl::use_low_gain(bool low) {
    low_gain_ = low;
    weak_checks_ = 0;
    tuner_.set_low_gain(low);
}

void VoiceControl::go_to(size_t index, uint32_t now_ms) {
    index_ = index;
    tuned_ms_ = now_ms;
    level_dbuv_ = snr_db_ = 0;
    open_ = false;
    use_low_gain(gain_ == Gain::LOW);
    fault_ = !tuner_.tune(frequencies_[index]);
}

Code VoiceControl::check(const Command &c) {
    bool good = false;
    switch (c.type) {
    case Type::TUNE:
        good = c.value == 0 || in_band(c.value);
        break;
    case Type::SCAN:
        good = c.frequency_count > 0 &&
               std::all_of(c.frequencies.begin(), c.frequencies.begin() + c.frequency_count, in_band);
        break;
    case Type::SET_SQUELCH:
        good = c.value <= 60;
        break;
    case Type::SET_GAIN:
        good = c.value <= uint32_t(Gain::LOW);
        break;
    default:
        return Code::UNKNOWN_COMMAND;
    }
    return good ? Code::OK : Code::OUT_OF_RANGE;
}

Code VoiceControl::apply(const Command &c, uint32_t now_ms) {
    Code code = check(c);
    if (code != Code::OK) return code;
    switch (c.type) {
    case Type::TUNE:
        if (c.value == 0)
            stop();
        else
            start(std::span(&c.value, 1), now_ms);
        break;
    case Type::SCAN:
        start(std::span(c.frequencies).first(c.frequency_count), now_ms);
        break;
    case Type::SET_SQUELCH:
        squelch_db_ = uint8_t(c.value);
        break;
    default:
        gain_ = Gain(c.value);
        use_low_gain(gain_ == Gain::LOW);
    }
    return Code::OK;
}

void VoiceControl::start(std::span<const uint32_t> frequencies, uint32_t now_ms) {
    std::copy(frequencies.begin(), frequencies.end(), frequencies_.begin());
    count_ = frequencies.size();
    go_to(0, now_ms);
}

void VoiceControl::stop() {
    count_ = 0;
    open_ = fault_ = false;
    level_dbuv_ = snr_db_ = 0;
    tuner_.off();
}

void VoiceControl::tick(uint32_t now_ms) {
    if (count_ == 0) return;
    if (fault_) {
        if (now_ms - tuned_ms_ >= RETRY_MS) go_to(index_, now_ms);
        return;
    }
    if (now_ms - tuned_ms_ < SETTLE_MS) return;
    if (!tuner_.measure(level_dbuv_, snr_db_)) {
        fault_ = true;
        open_ = false;
        tuned_ms_ = now_ms;
        return;
    }
    if (gain_ == Gain::AUTO) {
        weak_checks_ = low_gain_ && level_dbuv_ < WEAK_DBUV ? weak_checks_ + 1 : 0;
        if (!low_gain_ && level_dbuv_ >= STRONG_DBUV)
            use_low_gain(true);
        else if (weak_checks_ >= WEAK_CHECKS)
            use_low_gain(false);
    }
    int needed = squelch_db_ - (open_ ? HYSTERESIS_DB : 0);
    if (snr_db_ >= needed) {
        open_ = true;
        signal_ms_ = now_ms;
    } else if (now_ms - signal_ms_ >= HANG_MS) {
        open_ = false;
    }
    if (count_ < 2 || open_) return;
    bool conversation = signal_ms_ - tuned_ms_ <= now_ms - tuned_ms_;  // heard since tuning
    if (!conversation || now_ms - signal_ms_ >= REPLY_MS) go_to((index_ + 1) % count_, now_ms);
}

Voice VoiceControl::voice() const {
    Voice v;
    v.gain = low_gain_ ? Gain::LOW : Gain::HIGH;
    if (count_ == 0) return v;
    v.frequency_hz = frequencies_[index_];
    v.state = open_ ? VoiceState::RECEIVING : count_ > 1 ? VoiceState::SCANNING : VoiceState::QUIET;
    v.level_dbuv = level_dbuv_;
    v.snr_db = snr_db_;
    return v;
}

Health VoiceControl::health() const {
    if (count_ == 0) return Health::OFF;
    return fault_ ? Health::FAULT : Health::WORKING;
}

}  // namespace skywatch
