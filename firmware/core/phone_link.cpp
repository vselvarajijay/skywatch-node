#include "phone_link.h"

namespace skywatch {

namespace {

constexpr uint32_t LOST_MS = 300;  // far longer than a packet takes between the chips

size_t client(size_t phone) { return 1 + phone; }

}  // namespace

bool PhoneLink::take(Bytes message, uint32_t now_ms) {
    if (auto command = decode_phone_command(message)) {
        if (command->phone < PHONES && command->session &&
            command->session == phones_[command->phone].last.session)
            receiver_.on_command(client(command->phone), command->data);
        return true;
    }
    auto state = decode_phone_state(message);
    if (!state) return false;
    if (state->phone >= PHONES) return true;
    Phone &phone = phones_[state->phone];
    if (state->session != phone.last.session) {
        receiver_.outbox(client(state->phone)).reset();
        phone = {};
        phone.number = state->received;
    }
    phone.last = *state;
    // Still not there after so long: it was lost. Go on from what did arrive.
    if (now_ms - phone.sent_ms >= LOST_MS) phone.number = state->received;
    return true;
}

Bytes PhoneLink::next(MessageBuffer &buffer, uint32_t now_ms) {
    for (size_t i = 0; i < PHONES; i++) {
        size_t number = turn_;
        turn_ = (turn_ + 1) % PHONES;
        Phone &phone = phones_[number];
        uint8_t on_the_way = uint8_t(phone.number - phone.last.received);
        if (!phone.last.session || on_the_way >= phone.last.room) continue;
        std::array<uint8_t, MAX_PHONE_PACKET> data;
        size_t most = std::min<size_t>(phone.last.longest, data.size());
        size_t size = receiver_.outbox(client(number)).pull(std::span(data).first(most));
        if (size == 0) continue;
        phone.sent_ms = now_ms;
        return encode(PhonePacket{.phone = uint8_t(number),
                                  .session = phone.last.session,
                                  .number = phone.number++,
                                  .data = Bytes(data).first(size)},
                      buffer);
    }
    return {};
}

void PhoneLink::reset() {
    phones_ = {};
    for (size_t i = 0; i < PHONES; i++) receiver_.outbox(client(i)).reset();
}

bool PhoneLink::connected() const {
    return std::any_of(phones_.begin(), phones_.end(), [](auto &p) { return p.last.session; });
}

void PhoneQueue::put(const PhonePacket &packet) {
    if (!session_ || packet.session != session_) return;  // for a phone that has left
    if (count_ == PHONE_ROOM || packet.data.size() > MAX_PHONE_PACKET) return;
    size_t at = (start_ + count_++) % PHONE_ROOM;
    std::copy(packet.data.begin(), packet.data.end(), packets_[at].begin());
    sizes_[at] = uint8_t(packet.data.size());
    received_ = uint8_t(packet.number + 1);
}

Bytes PhoneQueue::front() const {
    return count_ ? Bytes(packets_[start_]).first(sizes_[start_]) : Bytes();
}

void PhoneQueue::pop() {
    if (!count_) return;
    start_ = (start_ + 1) % PHONE_ROOM;
    count_--;
}

PhoneState PhoneQueue::state(uint8_t phone) const {
    return {.phone = phone,
            .session = session_,
            .longest = longest_,
            .received = received_,
            .room = uint8_t(PHONE_ROOM - count_)};
}

}  // namespace skywatch
