#include <doctest/doctest.h>

#include <vector>

#include "contacts.h"

using namespace skywatch;

namespace {

AircraftReport heard(uint32_t address, bool position = true) {
    AircraftReport r;
    r.aircraft.address = address;
    r.heard = true;
    r.position_updated = position;
    return r;
}

std::vector<uint8_t> basic_id(char last) {
    std::vector<uint8_t> m(25);
    m[1] = 0x12;
    m[2] = uint8_t(last);
    return m;
}

}  // namespace

TEST_CASE("ages grow while an aircraft is only remembered") {
    AircraftTable table;
    std::optional<Aircraft> evicted;
    const Aircraft *a = table.update(heard(1, false), 1000, evicted);
    CHECK(a->seen_age_ds == 0);
    CHECK(a->position_age_ds == AGE_UNKNOWN);
    table.update(heard(1), 2000, evicted);
    AircraftReport remembered = heard(1, false);
    remembered.heard = false;
    a = table.update(remembered, 7500, evicted);
    CHECK(a->seen_age_ds == 55);
    CHECK(a->position_age_ds == 55);

    CHECK_FALSE(table.expire(61999));
    CHECK(table.expire(62000)->address == 1);
    CHECK(table.count() == 0);
    CHECK(table.update(remembered, 62100, evicted) == nullptr);  // does not come back
}

TEST_CASE("a full table drops the aircraft not heard for longest") {
    AircraftTable table;
    std::optional<Aircraft> evicted;
    for (uint32_t i = 0; i < 256; i++) table.update(heard(i), 1000 + i, evicted);
    table.update(heard(0), 2000, evicted);
    CHECK_FALSE(evicted);
    table.update(heard(1000), 2001, evicted);
    REQUIRE(evicted);
    CHECK(evicted->address == 1);
    CHECK(table.count() == 256);
}

TEST_CASE("one drone on Bluetooth and Wi-Fi becomes one contact") {
    DroneTable table;
    auto id = basic_id('A'), other = basic_id('B');
    std::vector<uint8_t> self_id(25, 0);
    self_id[0] = 0x32;
    DroneFrame bluetooth{.transmitter = {1}, .link = Link::BLUETOOTH_4, .messages = id};
    DroneFrame wifi{.transmitter = {2}, .link = Link::WIFI_BEACON, .messages = self_id};

    uint16_t first = table.update(bluetooth, 0).drone->track;
    uint16_t second = table.update(wifi, 10).drone->track;  // not known to be the same yet
    CHECK(first != second);
    wifi.messages = id;
    auto change = table.update(wifi, 20);
    REQUIRE(change.gone);
    CHECK(change.gone->track == second);
    CHECK(change.drone->track == first);
    CHECK(change.drone->links == 0b101);
    CHECK(table.count() == 1);
    CHECK_FALSE(table.update(wifi, 30).gone);

    DroneFrame stranger{.transmitter = {3}, .messages = other};
    CHECK(table.update(stranger, 40).drone->track != first);
    CHECK(table.count() == 2);
}

TEST_CASE("a flood of made-up drones cannot grow the table") {
    DroneTable table;
    auto id = basic_id('A');
    for (uint32_t i = 0; i < 1000; i++) {
        id[2] = uint8_t(i), id[3] = uint8_t(i >> 8);
        DroneFrame frame{.transmitter = {uint8_t(i), uint8_t(i >> 8)}, .messages = id};
        table.update(frame, i);
    }
    CHECK(table.count() == 64);
}
