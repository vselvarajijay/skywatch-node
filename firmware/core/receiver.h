// Ties the receivers to the clients: keeps the contacts, answers commands and reports.
#pragma once

#include "adsbee.h"
#include "contacts.h"
#include "outbox.h"
#include "voice.h"

namespace skywatch {

// What Receiver needs from the voice side, which may run in another task.
class VoicePort {
public:
    virtual ~VoicePort() = default;
    virtual Code command(const Command &command) = 0;
    virtual Voice voice() = 0;
    virtual Health health() = 0;
};

class Receiver {
public:
    static constexpr size_t MAX_CLIENTS = 4;

    Receiver(VoicePort &voice, const Hello &hello) : voice_(voice), hello_(hello) {}

    // A client's queue is for the caller to empty. Client 0 is the USB port.
    Outbox &outbox(size_t client) { return outboxes_[client]; }

    void on_command(size_t client, Bytes message);
    void on_aircraft(const AircraftReport &report, uint32_t now_ms);
    void on_drone_chip(Bytes message, uint32_t now_ms);
    void on_audio(const Audio &audio);
    // Call often. Sends the status every second and forgets old contacts.
    void tick(uint32_t now_ms, Health aircraft);

    // True once after a client on USB asked to program the drone chip.
    bool take_programming_request();
    // False when the drone chip has been silent and needs a restart.
    bool drone_chip_ok(uint32_t now_ms) const;
    void drone_chip_restarted(uint32_t now_ms);
    // Whether one was heard within the last second.
    bool aircraft_lately(uint32_t now_ms) const { return lately(aircraft_ms_, now_ms); }
    bool drone_lately(uint32_t now_ms) const { return lately(drone_ms_, now_ms); }
    Health drones() const { return drones_; }

private:
    static bool lately(std::optional<uint32_t> heard_ms, uint32_t now_ms) {
        return heard_ms && now_ms - *heard_ms < 1000;
    }
    void to_all(Bytes message, uint8_t subscription);

    VoicePort &voice_;
    Hello hello_;
    std::array<Outbox, MAX_CLIENTS> outboxes_{};
    AircraftTable aircraft_;
    DroneTable drone_table_;
    MessageBuffer buffer_{};
    Health drones_ = Health::STARTING;
    std::optional<uint32_t> aircraft_ms_, drone_ms_;
    uint32_t drone_chip_ms_ = 0, status_ms_ = 0, voice_ms_ = 0;
    Voice last_voice_;
    bool programming_ = false;
};

}  // namespace skywatch
