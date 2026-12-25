#include "contacts.h"

namespace skywatch {

namespace {

// A free place, or the contact not heard for longest.
template <typename Contacts>
auto &place_for_new(Contacts &contacts, uint32_t now_ms) {
    auto *best = &contacts[0];
    for (auto &c : contacts) {
        if (!c.used) return c;
        if (now_ms - c.seen_ms > now_ms - best->seen_ms) best = &c;
    }
    return *best;
}

template <typename Contacts>
size_t count_used(const Contacts &contacts) {
    return size_t(std::count_if(contacts.begin(), contacts.end(), [](auto &c) { return c.used; }));
}

template <typename Contacts>
auto *find_expired(Contacts &contacts, uint32_t now_ms) {
    auto it = std::find_if(contacts.begin(), contacts.end(), [&](auto &c) {
        return c.used && now_ms - c.seen_ms >= FORGET_AFTER_MS;
    });
    return it == contacts.end() ? nullptr : &*it;
}

}  // namespace

uint16_t age_ds(uint32_t now_ms, uint32_t then_ms) {
    return uint16_t(std::min<uint32_t>((now_ms - then_ms) / 100, AGE_UNKNOWN - 1));
}

const Aircraft *AircraftTable::update(const AircraftReport &report, uint32_t now_ms,
                                      std::optional<Aircraft> &evicted) {
    evicted.reset();
    const Aircraft &a = report.aircraft;
    auto it = std::find_if(contacts_.begin(), contacts_.end(), [&](const AircraftContact &c) {
        return c.used && c.aircraft.address == a.address && c.aircraft.source == a.source &&
               c.aircraft.address_kind == a.address_kind;
    });
    AircraftContact *contact = it == contacts_.end() ? nullptr : &*it;
    if (!contact) {
        // The module repeats what it remembers. Do not bring back a contact already given up.
        if (!report.heard) return nullptr;
        contact = &place_for_new(contacts_, now_ms);
        if (contact->used) evicted = contact->aircraft;
        *contact = {};
        contact->used = true;
    }
    contact->aircraft = a;
    if (report.heard) contact->seen_ms = now_ms;
    if (report.position_updated) {
        contact->position_ms = now_ms;
        contact->position_timed = true;
    }
    contact->aircraft.seen_age_ds = age_ds(now_ms, contact->seen_ms);
    if (contact->position_timed)
        contact->aircraft.position_age_ds = age_ds(now_ms, contact->position_ms);
    return &contact->aircraft;
}

std::optional<Aircraft> AircraftTable::expire(uint32_t now_ms) {
    auto *contact = find_expired(contacts_, now_ms);
    if (!contact) return {};
    contact->used = false;
    return contact->aircraft;
}

size_t AircraftTable::count() const { return count_used(contacts_); }

bool DroneTable::Contact::sent_by(const std::array<uint8_t, 6> &transmitter) const {
    auto end = transmitters.begin() + transmitter_count;
    return used && std::find(transmitters.begin(), end, transmitter) != end;
}

void DroneTable::Contact::add(const std::array<uint8_t, 6> &transmitter) {
    transmitters[next_transmitter] = transmitter;
    next_transmitter = (next_transmitter + 1) % transmitters.size();
    transmitter_count = std::min(transmitter_count + 1, transmitters.size());
}

DroneTable::Change DroneTable::update(const DroneFrame &frame, uint32_t now_ms) {
    Change change;
    auto it = std::find_if(contacts_.begin(), contacts_.end(),
                           [&](const Contact &c) { return c.sent_by(frame.transmitter); });
    Contact *contact = it == contacts_.end() ? nullptr : &*it;

    Drone heard = contact ? contact->drone : Drone{};
    DroneUpdate update = read_remote_id(frame.messages, heard);
    if (!update.any) return change;

    // Is this ID already known from another transmitter?
    Contact *same = nullptr;
    if (heard.known & Drone::ID)
        for (Contact &c : contacts_)
            if (c.used && &c != contact && c.drone.known & Drone::ID &&
                c.drone.id_kind == heard.id_kind && c.drone.id == heard.id)
                same = &c;
    if (same) {
        if (contact) {
            change.gone = contact->drone;
            contact->used = false;
        }
        contact = same;
        contact->add(frame.transmitter);
        heard = contact->drone;
        update = read_remote_id(frame.messages, heard);
    } else if (!contact) {
        contact = &place_for_new(contacts_, now_ms);
        if (contact->used) change.gone = contact->drone;
        *contact = {};
        contact->used = true;
        contact->add(frame.transmitter);
        heard.track = next_track_++;
        if (next_track_ == 0) next_track_ = 1;
    }
    heard.links |= uint8_t(1 << uint8_t(frame.link));
    heard.signal_dbm = frame.signal_dbm;
    contact->seen_ms = now_ms;
    if (update.position) contact->position_ms = now_ms;
    heard.seen_age_ds = 0;
    heard.position_age_ds =
        heard.known & Drone::POSITION ? age_ds(now_ms, contact->position_ms) : AGE_UNKNOWN;
    contact->drone = heard;
    change.drone = &contact->drone;
    return change;
}

std::optional<Drone> DroneTable::expire(uint32_t now_ms) {
    auto *contact = find_expired(contacts_, now_ms);
    if (!contact) return {};
    contact->used = false;
    return contact->drone;
}

size_t DroneTable::count() const { return count_used(contacts_); }

}  // namespace skywatch
