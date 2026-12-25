#include <doctest/doctest.h>

#include <vector>

#include "receiver.h"

using namespace skywatch;

namespace {

struct FakeVoice : VoicePort {
    Code command(const Command &c) override {
        last = c;
        return Code::OK;
    }
    Voice voice() override { return {}; }
    Health health() override { return Health::OFF; }
    Command last{};
};

struct Bench {
    FakeVoice voice;
    Receiver receiver{voice, Hello{}};
    std::vector<uint8_t> next(size_t client) {
        std::array<uint8_t, 257> out;
        size_t size = receiver.outbox(client).pull_one(out);
        return {out.begin(), out.begin() + size};
    }
    void send(size_t client, std::vector<uint8_t> command) { receiver.on_command(client, command); }
};

}  // namespace

TEST_CASE("each client gets what it asked for") {
    Bench b;
    b.send(0, {0x81, 1, Subscription::AIRCRAFT});
    b.send(1, {0x81, 1, Subscription::DRONES});
    CHECK(b.next(0) == std::vector<uint8_t>{0x40, 2, 0x81, 0});
    CHECK(b.next(1).size() == 4);
    AircraftReport report;
    report.heard = true;
    b.receiver.on_aircraft(report, 100);
    CHECK(b.next(0)[0] == uint8_t(Type::AIRCRAFT));
    CHECK(b.next(1).empty());
}

TEST_CASE("every command gets one answer") {
    Bench b;
    b.send(2, {0x80, 0});
    CHECK(b.next(2)[0] == uint8_t(Type::HELLO));
    CHECK(b.next(2).empty());
    b.send(2, {0x82, 4, 0x20, 0xAF, 0x2E, 0x07});
    CHECK(b.voice.last.value == 120500000);
    CHECK(b.next(2) == std::vector<uint8_t>{0x40, 2, 0x82, 0});
    b.send(2, {0x99, 0});
    CHECK(b.next(2) == std::vector<uint8_t>{0x40, 2, 0x99, uint8_t(Code::UNKNOWN_COMMAND)});
}

TEST_CASE("only USB may start programming the drone chip") {
    Bench b;
    b.send(1, {0x86, 0});
    CHECK(b.next(1)[3] == uint8_t(Code::NOT_ALLOWED));
    CHECK_FALSE(b.receiver.take_programming_request());
    b.send(0, {0x86, 0});
    CHECK(b.receiver.take_programming_request());
    CHECK_FALSE(b.receiver.take_programming_request());
}

TEST_CASE("the status says which receivers work and how long it has been quiet") {
    Bench b;
    b.send(0, {0x81, 1, Subscription::AIRCRAFT});
    b.next(0);
    AircraftReport report;
    report.heard = true;
    b.receiver.on_aircraft(report, 5000);
    b.next(0);
    MessageBuffer buffer;
    b.receiver.on_drone_chip(encode(DroneChipStatus{.radios_ok = true}, buffer), 5000);
    b.receiver.tick(8000, Health::WORKING);
    auto status = b.next(0);
    REQUIRE(status[0] == uint8_t(Type::STATUS));
    CHECK(status[2 + 4] == uint8_t(Health::WORKING));
    CHECK(status[2 + 5] == uint8_t(Health::WORKING));
    CHECK(status[2 + 7] == 3);       // seconds since an aircraft
    CHECK(status[2 + 9] == 0xFF);    // never a drone
    CHECK(status[2 + 11] == 1);      // one aircraft
    b.receiver.tick(8500, Health::WORKING);
    CHECK(b.next(0).empty());
    b.receiver.tick(66000, Health::WORKING);
    CHECK(b.next(0)[0] == uint8_t(Type::AIRCRAFT_GONE));
}

TEST_CASE("a silent drone chip is noticed") {
    Bench b;
    MessageBuffer buffer;
    b.receiver.on_drone_chip(encode(DroneChipStatus{.radios_ok = true}, buffer), 1000);
    CHECK(b.receiver.drone_chip_ok(5000));
    CHECK_FALSE(b.receiver.drone_chip_ok(6000));
    b.receiver.drone_chip_restarted(6000);
    CHECK(b.receiver.drones() == Health::FAULT);
    CHECK(b.receiver.drone_chip_ok(7000));
}
