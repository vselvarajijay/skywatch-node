// Both ends of the phones' path between the two chips, joined by a line that can lose messages.
#include <doctest/doctest.h>

#include <functional>
#include <vector>

#include "phone_link.h"

using namespace skywatch;

namespace {

struct FakeVoice : VoicePort {
    Code command(const Command &) override { return Code::OK; }
    Voice voice() override { return {}; }
    Health health() override { return Health::OFF; }
};

struct Bench {
    FakeVoice voice;
    Receiver receiver{voice, Hello{}};
    PhoneLink link{receiver};
    std::array<PhoneQueue, PHONES> queues;
    uint32_t now = 5000;
    std::function<bool()> lose = [] { return false; };

    void report(uint8_t phone) {
        MessageBuffer buffer;
        Bytes message = encode(queues[phone].state(phone), buffer);
        if (!lose()) CHECK(link.take(message, now));
    }
    void connect(uint8_t phone, uint8_t session, size_t longest = 244) {
        queues[phone].open(session);
        queues[phone].set_longest(longest);
        report(phone);
    }
    void command(uint8_t phone, uint8_t session, std::vector<uint8_t> data) {
        MessageBuffer buffer;
        link.take(encode(PhoneCommand{phone, session, data}, buffer), now);
    }
    // Main chip to drone chip, until it has no more to say or no more room.
    int pass() {
        MessageBuffer buffer;
        int count = 0;
        for (Bytes m; !(m = link.next(buffer, now)).empty(); count++) {
            auto packet = decode_phone_packet(m);
            REQUIRE(packet);
            if (lose()) continue;
            queues[packet->phone].put(*packet);
            report(packet->phone);
        }
        return count;
    }
    std::vector<uint8_t> hear(uint8_t phone) {
        Bytes front = queues[phone].front();
        std::vector<uint8_t> out(front.begin(), front.end());
        if (out.empty()) return out;
        queues[phone].pop();
        report(phone);
        return out;
    }
    void audio(uint16_t sequence) { receiver.on_audio({.sequence = sequence}); }
};

}  // namespace

TEST_CASE("a phone's commands are answered to that phone only") {
    Bench b;
    b.connect(1, 7);
    b.command(1, 7, {0x80, 0});
    CHECK(b.pass() == 1);
    CHECK(b.hear(1)[0] == uint8_t(Type::HELLO));
    CHECK(b.hear(0).empty());
    b.command(1, 6, {0x80, 0});  // from the connection before
    CHECK(b.pass() == 0);
    b.command(1, 7, {0x86, 0});
    b.pass();
    CHECK(b.hear(1)[3] == uint8_t(Code::NOT_ALLOWED));
}

TEST_CASE("nothing is sent before a phone asks for notifications") {
    Bench b;
    b.connect(0, 1, 0);
    CHECK(b.link.connected());
    b.command(0, 1, {0x80, 0});
    CHECK(b.pass() == 0);
    b.queues[0].set_longest(20);
    b.report(0);
    CHECK(b.pass() == 1);
    CHECK(b.hear(0).size() == 7);
}

TEST_CASE("a slow phone never overflows the drone chip or holds up another") {
    Bench b;
    b.connect(0, 1, 100);  // one block of sound in each packet
    b.connect(2, 1, 100);
    for (uint8_t phone : {0, 2}) b.command(phone, 1, {0x81, 1, Subscription::AUDIO});
    b.pass();
    b.hear(0), b.hear(2);
    for (uint16_t i = 0; i < 50; i++) {
        b.audio(i);
        b.pass();
        auto got = b.hear(2);
        REQUIRE(got.size() == 87);
        CHECK(got[2] == i);
    }
    CHECK(b.queues[0].state(0).room == 0);
    CHECK(b.receiver.outbox(1).dropped() > 0);
    CHECK(b.receiver.outbox(3).dropped() == 0);
    for (uint8_t i = 0; i < PHONE_ROOM; i++) CHECK(b.hear(0)[2] == i);
}

TEST_CASE("a new connection does not get what waited for the last one") {
    Bench b;
    b.connect(0, 1);
    b.command(0, 1, {0x81, 1, Subscription::AUDIO});
    b.connect(0, 2);
    b.audio(1);
    CHECK(b.pass() == 0);
    b.queues[0].put({.phone = 0, .session = 1, .number = 0, .data = {}});
    CHECK(b.queues[0].front().empty());
    b.queues[0].close();
    b.report(0);
    CHECK_FALSE(b.link.connected());
}

TEST_CASE("the link recovers from lost messages and keeps their order") {
    Bench b;
    uint32_t random = 1;
    b.connect(0, 1, 100);
    b.command(0, 1, {0x81, 1, Subscription::AUDIO});
    b.pass();
    b.hear(0);
    int heard = 0, last = -1;
    for (int i = 0; i < 6000; i++) {
        bool noisy = i < 5000;
        b.lose = [&] { return noisy && (random = random * 1103515245 + 12345) >> 16 & 1; };
        b.audio(uint16_t(i));
        b.now += 20;
        if (b.now % PHONE_REPORT_MS < 20) b.report(0);
        b.pass();
        while (true) {
            auto got = b.hear(0);
            if (got.empty()) break;
            int sequence = got[2] | got[3] << 8;
            CHECK(sequence > last);
            last = sequence;
            heard += !noisy;
        }
    }
    CHECK(heard > 970);  // well again within 0.6 s of the line
    CHECK(last == 5999);
}

TEST_CASE("a restart of the drone chip forgets its phones") {
    Bench b;
    b.connect(0, 1);
    b.command(0, 1, {0x80, 0});
    b.link.reset();
    CHECK_FALSE(b.link.connected());
    CHECK(b.pass() == 0);
    b.connect(0, 1);  // it may pick the same number again
    b.command(0, 1, {0x80, 0});
    CHECK(b.pass() == 1);
}
