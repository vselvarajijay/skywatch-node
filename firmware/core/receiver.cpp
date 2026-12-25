#include "receiver.h"

#include <utility>

namespace skywatch {

namespace {

constexpr uint32_t DRONE_CHIP_SILENCE_MS = 5000;  // it reports every second

uint16_t quiet_s(std::optional<uint32_t> heard_ms, uint32_t now_ms) {
    if (!heard_ms) return AGE_UNKNOWN;
    return uint16_t(std::min<uint32_t>((now_ms - *heard_ms) / 1000, AGE_UNKNOWN - 1));
}

}  // namespace

void Receiver::to_all(Bytes message, uint8_t subscription) {
    for (Outbox &outbox : outboxes_) outbox.push(message, subscription);
}

void Receiver::on_command(size_t client, Bytes message) {
    Outbox &outbox = outboxes_[client];
    Result result{.command = message.empty() ? Type::RESULT : Type(message[0])};
    auto command = decode_command(message, result.code);
    if (command) switch (command->type) {
        case Type::GET_HELLO:
            outbox.push(encode(hello_, buffer_));
            return;  // the answer is enough
        case Type::SUBSCRIBE:
            outbox.subscribe(uint8_t(command->value));
            if (command->value & Subscription::VOICE)
                outbox.push(encode(voice_.voice(), buffer_));
            break;
        case Type::PROGRAM_DRONE_CHIP:
            if (client == 0)
                programming_ = true;
            else
                result.code = Code::NOT_ALLOWED;
            break;
        default:
            result.code = voice_.command(*command);
        }
    outbox.push(encode(result, buffer_));
}

void Receiver::on_aircraft(const AircraftReport &report, uint32_t now_ms) {
    if (report.heard) aircraft_ms_ = now_ms;
    std::optional<Aircraft> evicted;
    const Aircraft *aircraft = aircraft_.update(report, now_ms, evicted);
    if (evicted) to_all(encode_gone(*evicted, buffer_), Subscription::AIRCRAFT);
    if (aircraft) to_all(encode(*aircraft, buffer_), Subscription::AIRCRAFT);
}

void Receiver::on_drone_chip(Bytes message, uint32_t now_ms) {
    if (auto status = decode_drone_chip_status(message)) {
        drone_chip_ms_ = now_ms;
        drones_ = status->radios_ok ? Health::WORKING : Health::FAULT;
    } else if (auto frame = decode_drone_frame(message)) {
        DroneTable::Change change = drone_table_.update(*frame, now_ms);
        if (change.gone) to_all(encode_gone(*change.gone, buffer_), Subscription::DRONES);
        if (!change.drone) return;
        drone_ms_ = now_ms;
        to_all(encode(*change.drone, buffer_), Subscription::DRONES);
    }
}

void Receiver::on_audio(const Audio &audio) {
    to_all(encode(audio, buffer_), Subscription::AUDIO);
}

void Receiver::tick(uint32_t now_ms, Health aircraft) {
    while (auto gone = aircraft_.expire(now_ms))
        to_all(encode_gone(*gone, buffer_), Subscription::AIRCRAFT);
    while (auto gone = drone_table_.expire(now_ms))
        to_all(encode_gone(*gone, buffer_), Subscription::DRONES);

    Voice voice = voice_.voice();
    bool changed = voice.state != last_voice_.state ||
                   voice.frequency_hz != last_voice_.frequency_hz || voice.gain != last_voice_.gain;
    if (changed || (voice.state != VoiceState::OFF && now_ms - voice_ms_ >= 250)) {
        voice_ms_ = now_ms;
        last_voice_ = voice;
        to_all(encode(voice, buffer_), Subscription::VOICE);
    }

    if (now_ms - status_ms_ < 1000) return;
    status_ms_ = now_ms;
    Status status;
    status.uptime_s = now_ms / 1000;
    status.aircraft = aircraft;
    status.drones = drones_;
    status.voice = voice_.health();
    status.aircraft_quiet_s = quiet_s(aircraft_ms_, now_ms);
    status.drones_quiet_s = quiet_s(drone_ms_, now_ms);
    status.aircraft_count = uint16_t(aircraft_.count());
    status.drone_count = uint16_t(drone_table_.count());
    for (Outbox &outbox : outboxes_) {
        if (!outbox.subscriptions()) continue;  // nobody there, or it has not asked yet
        status.dropped = outbox.dropped();
        outbox.push(encode(status, buffer_));
    }
}

bool Receiver::take_programming_request() { return std::exchange(programming_, false); }

bool Receiver::drone_chip_ok(uint32_t now_ms) const {
    return now_ms - drone_chip_ms_ < DRONE_CHIP_SILENCE_MS;
}

void Receiver::drone_chip_restarted(uint32_t now_ms) {
    drones_ = Health::FAULT;
    drone_chip_ms_ = now_ms;
}

}  // namespace skywatch
