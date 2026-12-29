// The phones' Bluetooth connections end in the drone chip, because only one radio on the board
// may use 2.4 GHz. This is how the two chips pass on what phones and the receiver say.
//
// The drone chip has room for a few packets for each phone. It reports that room whenever it
// changes and every PHONE_REPORT_MS, so a message lost between the chips costs little.
#pragma once

#include "receiver.h"

namespace skywatch {

constexpr size_t PHONES = 3;
constexpr size_t PHONE_ROOM = 4;  // packets for each phone
constexpr uint32_t PHONE_REPORT_MS = 250;
static_assert(PHONES < Receiver::MAX_CLIENTS);  // client 0 is USB

// On the main chip.
class PhoneLink {
public:
    explicit PhoneLink(Receiver &receiver) : receiver_(receiver) {}

    // Returns false if the message is not about phones.
    bool take(Bytes message, uint32_t now_ms);
    // The next message for the drone chip, or nothing.
    Bytes next(MessageBuffer &buffer, uint32_t now_ms);
    // The drone chip restarts, so every phone is gone.
    void reset();
    bool connected() const;

private:
    struct Phone {
        PhoneState last{};       // what the drone chip said
        uint8_t number = 0;      // of the next packet
        uint32_t sent_ms = 0;
    };
    Receiver &receiver_;
    std::array<Phone, PHONES> phones_{};
    size_t turn_ = 0;
};

// On the drone chip: the packets that wait for one phone.
class PhoneQueue {
public:
    void open(uint8_t session) { *this = {}, session_ = session; }
    void close() { *this = {}; }
    uint8_t session() const { return session_; }
    void set_longest(size_t size) { longest_ = uint8_t(std::min(size, MAX_PHONE_PACKET)); }

    void put(const PhonePacket &packet);
    // The first packet, or nothing.
    Bytes front() const;
    void pop();
    PhoneState state(uint8_t phone) const;

private:
    uint8_t session_ = 0, longest_ = 0, received_ = 0;
    size_t start_ = 0, count_ = 0;
    std::array<uint8_t, PHONE_ROOM> sizes_{};
    std::array<std::array<uint8_t, MAX_PHONE_PACKET>, PHONE_ROOM> packets_{};
};

}  // namespace skywatch
