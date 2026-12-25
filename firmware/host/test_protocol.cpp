#include <doctest/doctest.h>

#include <random>
#include <vector>

#include "framing.h"
#include "outbox.h"

using namespace skywatch;

TEST_CASE("the checksum's published check value") {
    const char *text = "123456789";
    CHECK(crc16(Bytes(reinterpret_cast<const uint8_t *>(text), 9)) == 0x29B1);
}

TEST_CASE("frames of every length survive, with and without zeros") {
    std::mt19937 random(1);
    FrameReader reader;
    std::array<uint8_t, MAX_FRAME> frame;
    for (size_t length = 0; length <= 255; length++)
        for (int range : {1, 3, 256}) {
            std::vector<uint8_t> message(2 + length);
            for (uint8_t &b : message) b = uint8_t(range == 256 ? 1 + random() % 255 : random() % range);
            message[1] = uint8_t(length);
            Bytes encoded = encode_frame(message, frame);
            REQUIRE(!encoded.empty());
            CHECK(std::count(encoded.begin(), encoded.end(), 0) == 1);
            std::vector<uint8_t> got;
            for (uint8_t b : encoded) {
                Bytes m = reader.take(b);
                if (!m.empty()) got.assign(m.begin(), m.end());
            }
            CHECK(got == message);
        }
    CHECK(reader.bad_frames() == 0);
}

TEST_CASE("the reader recovers after damage and noise") {
    std::mt19937 random(2);
    std::array<uint8_t, MAX_FRAME> frame;
    std::vector<uint8_t> message = {0x82, 4, 1, 2, 3, 4};
    Bytes encoded = encode_frame(message, frame);
    FrameReader reader;
    for (int i = 0; i < 5000; i++) reader.take(uint8_t(random()));
    reader.take(0);
    int good = 0;
    for (size_t damaged = 0; damaged < encoded.size() - 1; damaged++) {
        for (size_t i = 0; i < encoded.size(); i++)
            CHECK(reader.take(uint8_t(encoded[i] ^ (i == damaged ? 0x40 : 0))).empty());
        for (uint8_t b : encoded) good += !reader.take(b).empty();
    }
    CHECK(good == int(encoded.size()) - 1);
}

TEST_CASE("commands with a wrong length or type are refused") {
    auto error = [](std::vector<uint8_t> message) {
        Code code;
        CHECK_FALSE(decode_command(message, code));
        return code;
    };
    CHECK(error({}) == Code::BAD_LENGTH);
    CHECK(error({0x82, 3, 0, 0, 0}) == Code::BAD_LENGTH);
    CHECK(error({0x82, 4, 0, 0, 0}) == Code::BAD_LENGTH);
    CHECK(error({0x83, 1, 17}) == Code::OUT_OF_RANGE);
    CHECK(error({0x83, 1, 2}) == Code::BAD_LENGTH);
    CHECK(error({0x10, 0}) == Code::UNKNOWN_COMMAND);

    Code code;
    std::vector<uint8_t> longer = {0x84, 2, 9, 1};  // from a later version
    CHECK(decode_command(longer, code)->value == 9);
}

TEST_CASE("the outbox sends voice first and counts what it drops") {
    Outbox outbox;
    outbox.subscribe(Subscription::DRONES | Subscription::AUDIO);
    MessageBuffer buffer;
    outbox.push(encode(Aircraft{}, buffer), Subscription::AIRCRAFT);  // not asked for
    outbox.push(encode(Drone{}, buffer), Subscription::DRONES);
    outbox.push(encode(Audio{}, buffer), Subscription::AUDIO);
    std::array<uint8_t, 180> packet;
    size_t size = outbox.pull(packet);
    CHECK(packet[0] == uint8_t(Type::AUDIO));
    CHECK(packet[2 + 85] == uint8_t(Type::DRONE));
    CHECK(size == 2 + 85 + 2 + packet[2 + 85 + 1]);
    CHECK(outbox.pull(packet) == 0);

    for (int i = 0; i < 1000; i++) outbox.push(encode(Drone{}, buffer), Subscription::DRONES);
    CHECK(outbox.dropped() > 0);
    // What did get in is still whole.
    while (size_t n = outbox.pull_one(packet)) CHECK(n == size_t(2) + packet[1]);
}
