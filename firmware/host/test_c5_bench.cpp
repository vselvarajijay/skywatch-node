// The opt-in C5 diagnostics are tested with local data only.
#include <doctest/doctest.h>

#include "../drone/main/bench.h"
#include "remote_id.h"

extern "C" {
#include <opendroneid.h>
#include <odid_wifi.h>
}

using namespace skywatch;
using namespace skywatch::bench;

TEST_CASE("C5 control profiles keep Wi-Fi, BLE and the production schedule separate") {
    CHECK_FALSE(profile("ble").wifi);
    CHECK(profile("ble").bluetooth);
    CHECK_FALSE(profile("wifi-149").bluetooth);
    CHECK(profile("wifi-149").fixed == 149);
    CHECK(profile("both-6").fixed == 6);
    CHECK(profile("both-6").bluetooth);
    CHECK_FALSE(profile("both-hop").vary);
    CHECK(profile("both-vary").vary);
    CHECK_FALSE(profile("wifi-36").wifi);
    CHECK_FALSE(profile("both-").bluetooth);
    CHECK(wifi_source(6) == W6);
    CHECK(wifi_source(44) == W44);
    CHECK(wifi_source(149) == W149);
    CHECK(wifi_source(0) == W_OTHER);
    CHECK(wifi_source(36) == W_OTHER);
}

TEST_CASE("C5 equal dwell has one visit per channel and recovers after failed tunes") {
    constexpr uint8_t order[] = {6, 149, 6, 44, 6, 1, 6, 11};
    CHECK_FALSE(profile("wifi-equal").bluetooth);
    CHECK(profile("both-equal").bluetooth);
    Schedule scan{profile("both-equal")};
    for (int sweep = 0; sweep < 2; ++sweep) {
        for (uint8_t next : {6, 149, 44, 1, 11}) {
            auto tune = [&](uint8_t channel, uint32_t ms) {
                CHECK(channel == next);
                CHECK(ms == 1040);
                return channel != 44;
            };
            CHECK(scan.visit(order, scan.dwell(220), tune) == (next != 44));
            CHECK(scan.pending());
        }
    }
}

TEST_CASE("C5 fixed channel retries without repeatedly resetting a successful tune") {
    constexpr uint8_t order[] = {6, 149};
    Schedule scan{profile("wifi-44")};
    bool result = false;
    auto tune = [&](uint8_t ch, uint32_t ms) {
        CHECK(ch == 44);
        CHECK(ms == 0);
        return result;
    };
    CHECK_FALSE(Schedule{profile("ble")}.pending());
    CHECK(scan.pending());
    CHECK_FALSE(scan.visit(order, 220, tune));
    CHECK(scan.pending());
    result = true;
    CHECK(scan.visit(order, 220, tune));
    CHECK_FALSE(scan.pending());
}

TEST_CASE("A failed hop stays visible and the varied timing changes only on whole sweeps") {
    constexpr uint8_t order[] = {6, 149, 6, 44, 6, 1, 6, 11};
    Schedule scan{profile("both-vary")};
    for (uint32_t expected : {140, 220, 240, 240, 220, 140}) {
        for (uint8_t next : order) {
            auto tune = [&](uint8_t channel, uint32_t dwell_ms) {
                CHECK(channel == next);
                CHECK(dwell_ms == expected);
                return channel != 149;
            };
            CHECK(scan.visit(order, scan.dwell(220), tune) == (next != 149));
        }
    }
}

TEST_CASE("Remote ID sequence values survive decoding for direct comparison with test packets") {
    ODID_UAS_Data data;
    odid_initUasData(&data);
    data.BasicIDValid[0] = 1;
    data.BasicID[0].IDType = ODID_IDTYPE_SERIAL_NUMBER;
    data.BasicID[0].UAType = ODID_UATYPE_HELICOPTER_OR_MULTIROTOR;
    strcpy(data.BasicID[0].UASID, "1581F4FEST0000000001");
    const char mac[] = {2, 3, 4, 5, 6, 7};
    uint8_t frame[1024];
    Link link{};
    int n = odid_wifi_build_message_pack_beacon_frame(&data, mac, "test", 4, 100, 137, frame,
                                                      sizeof frame);
    REQUIRE(n > 0);
    Bytes beacon(frame, size_t(n));
    CHECK(counter(beacon, remote_id_in_wifi(beacon, link)) == 137);
    n = odid_wifi_build_message_pack_nan_action_frame(&data, mac, 99, frame, sizeof frame);
    REQUIRE(n > 0);
    Bytes nan(frame, size_t(n));
    CHECK(counter(nan, remote_id_in_wifi(nan, link)) == 99);
    uint8_t advert[31] = {30, 0x16, 0xFA, 0xFF, 0x0D, 255};
    CHECK(counter(advert, remote_id_in_bluetooth(advert)) == 255);
    CHECK(counter(advert, {}) == -1);
    CHECK(counter(advert, advert) == -1);
}
