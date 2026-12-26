// Exercise the real contact tables and client queues. Draining an outbox here does
// not model available radio time, an ESP task queue or actual phone throughput.
#include <doctest/doctest.h>

#include <algorithm>
#include <vector>

#include "receiver.h"

using namespace skywatch;

namespace {

struct Listening : VoicePort {
    Code command(const Command &) override { return Code::NOT_ALLOWED; }
    Voice voice() override { return {.state = VoiceState::RECEIVING}; }
    Health health() override { return Health::WORKING; }
};

// One USB message at a time, or whole messages packed into BLE notifications.
using Messages = std::vector<std::vector<uint8_t>>;

Messages drain(Outbox &outbox, size_t mtu = 0) {
    Messages messages;
    MessageBuffer packet;
    while (true) {
        size_t n = mtu ? outbox.pull(std::span(packet).first(mtu - 3)) : outbox.pull_one(packet);
        if (!n) return messages;
        for (size_t pos = 0; pos < n;) {
            REQUIRE(pos + 2 <= n);
            size_t end = pos + 2 + packet[pos + 1];
            REQUIRE(end <= n);
            messages.emplace_back(packet.begin() + pos, packet.begin() + end);
            pos = end;
        }
    }
}

// Spread 256 aircraft reports, 64 drone reports and 50 audio frames over one second.
// Each aircraft address is reported on both bands, producing two distinct contacts.
void publish(Receiver &receiver, uint16_t frame) {
    const uint32_t now = frame * 20;
    for (unsigned i = frame % 50; i < 256; i += 50) {
        AircraftReport report;
        report.aircraft.address = 1 + i / 2;
        report.aircraft.source = i % 2 ? Source::MHZ_1090 : Source::MHZ_978;
        report.heard = true;
        receiver.on_aircraft(report, now);
    }
    for (unsigned i = frame % 50; i < 64; i += 50) {
        std::array<uint8_t, REMOTE_ID_MESSAGE> id{
            0, 0x12, uint8_t('0' + i / 10), uint8_t('0' + i % 10)};
        DroneFrame drone{.transmitter = {2, uint8_t(i)}, .messages = id};
        MessageBuffer buffer;
        receiver.on_drone_chip(encode(drone, buffer), now);
    }
    receiver.on_audio(Audio{.sequence = frame});
}

}  // namespace

TEST_CASE("a stalled phone cannot consume another client's reports or drop budget") {
    Listening voice;
    Receiver receiver(voice, Hello{});
    for (size_t i = 0; i < Receiver::MAX_CLIENTS; ++i)
        receiver.outbox(i).subscribe(AIRCRAFT | DRONES | AUDIO);

    // Serve USB and two phones each frame. Let the third phone stall for two seconds.
    size_t sent = 0;
    for (uint16_t frame = 0; frame < 100; ++frame) {
        publish(receiver, frame);
        auto usb = drain(receiver.outbox(0));
        REQUIRE_FALSE(usb.empty());
        REQUIRE(usb.front().size() >= 4);
        CHECK(usb.front()[0] == uint8_t(Type::AUDIO));
        CHECK(Reader(Bytes(usb.front()).subspan(2)).u16() == frame);
        CHECK(drain(receiver.outbox(1), 100) == usb);
        CHECK(drain(receiver.outbox(2), 247) == usb);
        sent += usb.size();
    }
    REQUIRE(sent == 2 * (256 + 64 + 50));
    size_t delivered = drain(receiver.outbox(3), 100).size();
    REQUIRE(delivered < sent);

    // After recovery each public status must report just that client's losses.
    MessageBuffer buffer;
    receiver.on_drone_chip(encode(DroneChipStatus{.radios_ok = true}, buffer), 2000);
    receiver.tick(2000, Health::WORKING);
    for (size_t i = 0; i < Receiver::MAX_CLIENTS; ++i) {
        auto status = drain(receiver.outbox(i));
        REQUIRE(status.size() == 1);
        Status expected{.uptime_s = 2, .aircraft = Health::WORKING, .drones = Health::WORKING,
                        .voice = Health::WORKING, .aircraft_quiet_s = 0, .drones_quiet_s = 0,
                        .aircraft_count = 256, .drone_count = 64,
                        .dropped = i == 3 ? uint32_t(sent - delivered) : 0};
        Bytes bytes = encode(expected, buffer);
        CHECK(status.front() == std::vector<uint8_t>(bytes.begin(), bytes.end()));
    }

    publish(receiver, 100);
    CHECK(drain(receiver.outbox(3), 100) == drain(receiver.outbox(0)));
}

TEST_CASE("a full telemetry queue keeps audio and delivers whole messages after an MTU change") {
    Outbox out;
    MessageBuffer buffer;
    for (uint32_t i = 0; i < 512; ++i) out.push(encode(Aircraft{.address = i + 1}, buffer));
    uint32_t lost = out.dropped();
    REQUIRE(lost > 0);
    out.push(encode(Audio{.sequence = 42}, buffer));
    // The initial default BLE MTU cannot hold either message.
    CHECK(drain(out, 23).empty());
    CHECK(out.dropped() == lost);
    auto recovered = drain(out, 100);
    REQUIRE(recovered.size() + lost == 513);
    REQUIRE_FALSE(recovered.empty());
    CHECK(recovered.front()[0] == uint8_t(Type::AUDIO));
    for (size_t i = 1; i < recovered.size(); ++i) {
        CHECK(recovered[i][0] == uint8_t(Type::AIRCRAFT));
        CHECK(Reader(Bytes(recovered[i]).subspan(2)).u32() == i);
    }
}

TEST_CASE("busy-site packing demand and audio continuity are separate from telemetry loss") {
    Listening voice;
    Receiver receiver(voice, Hello{});
    for (size_t i = 1; i <= 3; ++i)
        receiver.outbox(i).subscribe(AIRCRAFT | DRONES | AUDIO);

    // One second of deterministic input. Count what the two promptly drained clients
    // would ask the BLE stack to send. No radio, retransmissions or status messages.
    struct Demand {
        size_t notifications = 0;
        size_t bytes = 0;
    };
    Demand small, large;
    MessageBuffer packet;
    auto count = [&](size_t client, size_t mtu, Demand &demand) {
        auto payload = std::span(packet).first(mtu - 3);
        while (size_t n = receiver.outbox(client).pull(payload)) {
            demand.notifications++;
            demand.bytes += n;
        }
    };

    // Force the third client to have just one notification slot per audio frame.
    // This is a deliberate service limit, not a prediction of a phone's throughput.
    Outbox &limited = receiver.outbox(3);
    for (uint16_t frame = 0; frame < 50; ++frame) {
        publish(receiver, frame);
        count(1, 100, small);
        count(2, 247, large);
        auto n = limited.pull(std::span(packet).first(100 - 3));
        MessageBuffer expected;
        Bytes audio = encode(Audio{.sequence = frame}, expected);
        REQUIRE(n == audio.size());
        CHECK(std::equal(audio.begin(), audio.end(), packet.begin()));
    }
    CHECK(receiver.outbox(1).dropped() == 0);
    CHECK(receiver.outbox(2).dropped() == 0);
    // Encoded sizes include the two-byte message header.
    CHECK(small.bytes == 256 * 51 + 64 * 70 + 50 * 87);
    CHECK(large.bytes == small.bytes);
    CHECK(small.notifications == 370);
    CHECK(large.notifications == 106);

    // All 50 audio frames arrived in order, even though telemetry overflowed.
    const auto pending = drain(limited, 100);
    REQUIRE(limited.dropped() > 0);
    CHECK(pending.size() + limited.dropped() == 256 + 64);
    for (const auto &message : pending) CHECK(message[0] != uint8_t(Type::AUDIO));
}
