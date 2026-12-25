// Messages waiting to go to one client. Voice goes first, so that it does not stutter when
// there are many aircraft. When the client is too slow, new messages are dropped and counted.
#pragma once

#include "protocol.h"

namespace skywatch {

template <size_t SIZE>
class MessageQueue {
public:
    bool push(Bytes message) {
        if (message.size() > SIZE - used_) return false;
        for (uint8_t byte : message) buffer_[(start_ + used_++) % SIZE] = byte;
        return true;
    }
    // The size of the first message, or 0.
    size_t front_size() const { return used_ ? 2 + buffer_[(start_ + 1) % SIZE] : 0; }
    size_t pop(std::span<uint8_t> out) {
        size_t size = front_size();
        if (size == 0 || size > out.size()) return 0;
        for (size_t i = 0; i < size; i++) out[i] = buffer_[(start_ + i) % SIZE];
        start_ = (start_ + size) % SIZE;
        used_ -= size;
        return size;
    }
    void clear() { start_ = used_ = 0; }

private:
    std::array<uint8_t, SIZE> buffer_{};
    size_t start_ = 0, used_ = 0;
};

class Outbox {
public:
    void reset() {
        voice_.clear();
        other_.clear();
        subscriptions_ = 0;
        dropped_ = 0;
    }
    void subscribe(uint8_t subscriptions) { subscriptions_ = subscriptions; }
    uint8_t subscriptions() const { return subscriptions_; }
    uint32_t dropped() const { return dropped_; }

    // Add a message. `subscription` 0 means every client gets it.
    void push(Bytes message, uint8_t subscription = 0) {
        if (message.empty() || (subscription && !(subscriptions_ & subscription))) return;
        bool voice = Type(message[0]) == Type::AUDIO;
        if (!(voice ? voice_.push(message) : other_.push(message))) dropped_++;
    }

    // Fill `out` with as many whole messages as fit. Returns the number of bytes.
    size_t pull(std::span<uint8_t> out) {
        size_t used = 0;
        while (size_t more = voice_.pop(out.subspan(used))) used += more;
        while (size_t more = other_.pop(out.subspan(used))) used += more;
        return used;
    }
    // One message, for a serial line.
    size_t pull_one(std::span<uint8_t> out) {
        size_t size = voice_.pop(out);
        return size ? size : other_.pop(out);
    }

private:
    MessageQueue<900> voice_;  // 200 ms
    MessageQueue<8192> other_;
    uint8_t subscriptions_ = 0;
    uint32_t dropped_ = 0;
};

}  // namespace skywatch
