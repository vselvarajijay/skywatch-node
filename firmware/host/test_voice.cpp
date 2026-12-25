#include <doctest/doctest.h>

#include <set>

#include "fake.h"

using namespace skywatch;

namespace {

struct Bench {
    FakeTuner tuner;
    VoiceControl control{tuner};
    uint32_t now = 1000;
    Code tune(uint32_t hz) { return control.apply({.type = Type::TUNE, .value = hz}, now); }
    Code scan(std::initializer_list<uint32_t> list) {
        Command c{.type = Type::SCAN, .frequency_count = uint8_t(list.size())};
        std::copy(list.begin(), list.end(), c.frequencies.begin());
        return control.apply(c, now);
    }
    Code set(Type type, uint32_t value) { return control.apply({.type = type, .value = value}, now); }
    void run(uint32_t ms) {
        for (uint32_t end = now + ms; now < end; control.tick(now)) now += VoiceControl::PERIOD_MS;
    }
};

}  // namespace

TEST_CASE("tunes inside the aircraft band only") {
    Bench b;
    CHECK(b.tune(117999999) == Code::OUT_OF_RANGE);
    CHECK(b.tune(137000001) == Code::OUT_OF_RANGE);
    CHECK(b.tune(100000000) == Code::OUT_OF_RANGE);
    CHECK(b.tuner.tunes == 0);
    CHECK(b.tune(120500000) == Code::OK);
    CHECK(b.tuner.frequency == 120500000);
    CHECK(b.tune(0) == Code::OK);
    CHECK(b.tuner.frequency == 0);
    CHECK(b.control.health() == Health::OFF);
}

TEST_CASE("squelch opens on a signal and closes after it") {
    Bench b;
    b.tune(120500000);
    b.run(1000);
    CHECK_FALSE(b.control.open());
    b.tuner.signal_on = 120500000;
    b.run(100);
    CHECK(b.control.open());
    CHECK(b.control.voice().state == VoiceState::RECEIVING);
    b.tuner.signal_on = 0;
    b.run(200);
    CHECK(b.control.open());  // a short gap does not cut the sound
    b.run(600);
    CHECK_FALSE(b.control.open());
    b.set(Type::SET_SQUELCH, 0);
    b.run(100);
    CHECK(b.control.open());
}

TEST_CASE("automatic gain changes on strong and weak signals without flapping") {
    Bench b;
    b.tune(120500000);
    b.tuner.level = STRONG_DBUV;
    b.run(300);
    CHECK(b.tuner.low_gain);
    b.tuner.level = 75;  // in between: stay
    b.run(2000);
    CHECK(b.tuner.low_gain);
    b.tuner.level = WEAK_DBUV - 1;
    b.run(200);
    CHECK(b.tuner.low_gain);  // not at once
    b.run(1000);
    CHECK_FALSE(b.tuner.low_gain);
    b.set(Type::SET_GAIN, uint32_t(Gain::LOW));
    b.run(3000);
    CHECK(b.tuner.low_gain);
}

TEST_CASE("a scan visits every channel, stops on a voice and waits for the answer") {
    Bench b;
    CHECK(b.scan({118000000, 120500000, 121500000}) == Code::OK);
    std::set<uint32_t> visited;
    for (int i = 0; i < 20; i++) {
        visited.insert(b.tuner.frequency);
        b.run(50);
    }
    CHECK(visited.size() == 3);
    b.tuner.signal_on = 121500000;
    b.run(1000);
    CHECK(b.tuner.frequency == 121500000);
    CHECK(b.control.open());
    b.tuner.signal_on = 0;
    b.run(2000);
    CHECK(b.tuner.frequency == 121500000);
    b.run(1500);
    CHECK(b.tuner.tunes > 5);
    CHECK(b.scan({118000000, 99000000}) == Code::OUT_OF_RANGE);
    CHECK(b.scan({}) == Code::OUT_OF_RANGE);
    CHECK(b.set(Type::SET_SQUELCH, 61) == Code::OUT_OF_RANGE);
    CHECK(b.set(Type::SET_GAIN, 3) == Code::OUT_OF_RANGE);
}

TEST_CASE("a receiver fault is reported and tried again") {
    Bench b;
    b.tuner.works = false;
    b.tune(120500000);
    b.run(1000);
    CHECK(b.control.health() == Health::FAULT);
    b.tuner.works = true;
    b.run(3000);
    CHECK(b.control.health() == Health::WORKING);
}
