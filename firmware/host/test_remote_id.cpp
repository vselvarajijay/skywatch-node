// The decoder is checked against the encoder of the official Open Drone ID library.
#include <doctest/doctest.h>

#include <cstring>
#include <random>
#include <vector>

extern "C" {
#include <opendroneid.h>
// This one needs the other first.
#include <odid_wifi.h>
}

#include "remote_id.h"

using namespace skywatch;

namespace {

ODID_UAS_Data flying_drone() {
    ODID_UAS_Data d;
    odid_initUasData(&d);
    d.BasicIDValid[0] = d.LocationValid = d.SystemValid = 1;
    d.BasicID[0].UAType = ODID_UATYPE_HELICOPTER_OR_MULTIROTOR;
    d.BasicID[0].IDType = ODID_IDTYPE_SERIAL_NUMBER;
    strcpy(d.BasicID[0].UASID, "1581F4FEST0000000001");
    d.Location.Status = ODID_STATUS_AIRBORNE;
    d.Location.Direction = 215;
    d.Location.SpeedHorizontal = 12.5f;
    d.Location.SpeedVertical = -1.5f;
    d.Location.Latitude = 37.7793;
    d.Location.Longitude = -122.4193;
    d.Location.AltitudeGeo = 95.5f;
    d.Location.HeightType = ODID_HEIGHT_REF_OVER_GROUND;
    d.Location.Height = 60;
    d.System.OperatorLocationType = ODID_OPERATOR_LOCATION_TYPE_LIVE_GNSS;
    d.System.OperatorLatitude = 37.7785;
    d.System.OperatorLongitude = -122.42;
    d.System.OperatorAltitudeGeo = 35;
    return d;
}

void check_flying_drone(const Drone &d) {
    CHECK(d.id_kind == 1);
    CHECK(d.craft_kind == 2);
    CHECK(memcmp(d.id.data(), "1581F4FEST0000000001", 20) == 0);
    CHECK(d.known == 0x3FF);
    CHECK(d.status == 2);
    CHECK(d.direction_deg == 215);
    CHECK(d.speed_cms == 1250);
    CHECK(d.vertical_speed_cms == -150);
    CHECK(std::abs(d.latitude_e7 - 377793000) <= 1);
    CHECK(std::abs(d.longitude_e7 + 1224193000) <= 1);
    CHECK(d.altitude_dm == 955);
    CHECK(d.height_dm == 600);
    CHECK(d.operator_kind == 1);
    CHECK(std::abs(d.operator_latitude_e7 - 377785000) <= 1);
    CHECK(d.operator_altitude_dm == 350);
}

Bytes location(ODID_Location_data data, ODID_Location_encoded &encoded) {
    REQUIRE(encodeLocationMessage(&encoded, &data) == ODID_SUCCESS);
    return Bytes(reinterpret_cast<uint8_t *>(&encoded), sizeof encoded);
}

}  // namespace

TEST_CASE("Wi-Fi beacon and neighbour awareness frames") {
    ODID_UAS_Data data = flying_drone();
    const char mac[] = {0x02, 0x11, 0x22, 0x33, 0x44, 0x55};
    uint8_t frame[1024];
    Link link;

    int size = odid_wifi_build_message_pack_beacon_frame(&data, mac, "drone", 5, 100, 1, frame,
                                                         sizeof frame);
    REQUIRE(size > 0);
    Bytes found = remote_id_in_wifi(Bytes(frame, size_t(size)), link);
    CHECK(link == Link::WIFI_BEACON);
    Drone from_beacon;
    CHECK(read_remote_id(found, from_beacon).position);
    check_flying_drone(from_beacon);

    size = odid_wifi_build_message_pack_nan_action_frame(&data, mac, 1, frame, sizeof frame);
    REQUIRE(size > 0);
    found = remote_id_in_wifi(Bytes(frame, size_t(size)), link);
    CHECK(link == Link::WIFI_NAN);
    Drone from_nan;
    CHECK(read_remote_id(found, from_nan).position);
    check_flying_drone(from_nan);

    // Cut short anywhere, a frame must not be read past its end.
    for (size_t cut = 0; cut < size_t(size); cut++) {
        std::vector<uint8_t> part(frame, frame + cut);
        Drone drone;
        read_remote_id(remote_id_in_wifi(part, link), drone);
    }
}

TEST_CASE("Bluetooth 4 messages, one at a time") {
    ODID_UAS_Data data = flying_drone();
    ODID_BasicID_encoded basic;
    ODID_Location_encoded where;
    ODID_System_encoded system;
    encodeBasicIDMessage(&basic, &data.BasicID[0]);
    encodeLocationMessage(&where, &data.Location);
    encodeSystemMessage(&system, &data.System);
    Drone drone;
    for (const void *message : {(void *)&basic, (void *)&where, (void *)&system}) {
        std::vector<uint8_t> advert = {0x1E, 0x16, 0xFA, 0xFF, 0x0D, 0x07};
        advert.resize(31);
        memcpy(advert.data() + 6, message, 25);
        Bytes found = remote_id_in_bluetooth(advert);
        REQUIRE(found.size() == 25);
        CHECK(read_remote_id(found, drone).any);
    }
    check_flying_drone(drone);
}

TEST_CASE("other advertisements are ignored") {
    std::vector<uint8_t> flags_and_name = {2, 1, 6, 5, 9, 'd', 'e', 'm', 'o'};
    CHECK(remote_id_in_bluetooth(flags_and_name).empty());
    std::vector<uint8_t> zero_length = {0, 0, 0, 0};
    CHECK(remote_id_in_bluetooth(zero_length).empty());
}

TEST_CASE("speed, direction and altitude over their whole range") {
    ODID_Location_data data = flying_drone().Location;
    ODID_Location_encoded encoded;
    for (float speed = 0; speed <= 254; speed += 0.5f) {
        data.SpeedHorizontal = speed;
        data.Direction = float(int(speed) % 360);
        data.AltitudeGeo = speed * 100;
        Drone drone;
        read_remote_id(location(data, encoded), drone);
        ODID_Location_data official;
        decodeLocationMessage(&official, &encoded);
        CHECK(drone.speed_cms == doctest::Approx(official.SpeedHorizontal * 100));
        CHECK(drone.direction_deg == official.Direction);
        CHECK(drone.altitude_dm == doctest::Approx(official.AltitudeGeo * 10));
    }
}

TEST_CASE("unknown values are left out and the last position is kept") {
    ODID_Location_data data = flying_drone().Location;
    ODID_Location_encoded encoded;
    Drone drone;
    read_remote_id(location(data, encoded), drone);
    data.Latitude = data.Longitude = 0;
    data.Direction = INV_DIR;
    data.SpeedHorizontal = INV_SPEED_H;
    data.SpeedVertical = INV_SPEED_V;
    data.AltitudeGeo = data.Height = INV_ALT;
    CHECK_FALSE(read_remote_id(location(data, encoded), drone).position);
    CHECK((drone.known & ~Drone::HEIGHT_ABOVE_GROUND) == Drone::POSITION);
    CHECK(std::abs(drone.latitude_e7 - 377793000) <= 1);
}

TEST_CASE("random bytes never read outside the buffer") {
    std::mt19937 random(1);
    for (int i = 0; i < 20000; i++) {
        std::vector<uint8_t> data(random() % 300);
        for (uint8_t &byte : data) byte = uint8_t(random());
        if (!data.empty() && i % 2) data[0] = i % 4 == 1 ? 0x80 : 0xD0;
        Link link;
        Drone drone;
        read_remote_id(remote_id_in_wifi(data, link), drone);
        read_remote_id(remote_id_in_bluetooth(data), drone);
        read_remote_id(data, drone);
    }
}
