// The aircraft and drones heard lately.
#pragma once

#include "csbee.h"
#include "remote_id.h"

namespace skywatch {

constexpr uint32_t FORGET_AFTER_MS = 60000;

// Tenths of a second since `then_ms`, for the age fields.
uint16_t age_ds(uint32_t now_ms, uint32_t then_ms);

struct AircraftContact {
    Aircraft aircraft;
    uint32_t seen_ms = 0, position_ms = 0;
    bool used = false, position_timed = false;
};

class AircraftTable {
public:
    // Returns the contact with its ages filled in. If the table was full, the one not heard for
    // longest makes room and is copied to `evicted`.
    const Aircraft *update(const AircraftReport &report, uint32_t now_ms,
                           std::optional<Aircraft> &evicted);
    // Remove one contact that has not been heard for a minute.
    std::optional<Aircraft> expire(uint32_t now_ms);
    size_t count() const;

private:
    std::array<AircraftContact, 256> contacts_{};
};

class DroneTable {
public:
    struct Change {
        const Drone *drone = nullptr;  // the one to report
        std::optional<Drone> gone;     // made room, or turned out to be the same drone
    };
    // A drone often sends the same thing over Bluetooth and Wi-Fi, from different addresses.
    // Those become one contact once they have shown the same ID.
    Change update(const DroneFrame &frame, uint32_t now_ms);
    std::optional<Drone> expire(uint32_t now_ms);
    size_t count() const;

private:
    struct Contact {
        Drone drone;
        std::array<std::array<uint8_t, 6>, 4> transmitters{};
        size_t transmitter_count = 0, next_transmitter = 0;
        uint32_t seen_ms = 0, position_ms = 0;
        bool used = false;

        bool sent_by(const std::array<uint8_t, 6> &transmitter) const;
        void add(const std::array<uint8_t, 6> &transmitter);
    };
    std::array<Contact, 64> contacts_{};
    uint16_t next_track_ = 1;
};

}  // namespace skywatch
