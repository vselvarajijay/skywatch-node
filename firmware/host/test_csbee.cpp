#include <doctest/doctest.h>

#include "csbee.h"
#include "fake.h"

using namespace skywatch;

// Flags: airborne, all values valid, position updated in the last second.
static const std::string AIRLINER =
    "#A:3C65AC,20000FF,DLH456,1000,3,37.61878,-122.37512,5000,5150,280,214,-1344,-1300,"
    "A8B8,31BE89F2,2,-72,3,1,4";

TEST_CASE("an airliner on 1090 MHz") {
    AircraftReport r;
    REQUIRE(read_csbee(csbee_line(AIRLINER), r) == Line::AIRCRAFT);
    const Aircraft &a = r.aircraft;
    CHECK(a.address == 0x3C65AC);
    CHECK(a.source == Source::MHZ_1090);
    CHECK(a.known == 0x1FF);
    CHECK(a.flags == Aircraft::AIRBORNE);
    CHECK(std::string(a.callsign) == "DLH456");
    CHECK(a.squawk == 1000);
    CHECK(a.category == 3);
    CHECK(a.latitude_e7 == 376187800);
    CHECK(a.longitude_e7 == -1223751200);
    CHECK(a.baro_altitude_ft == 5000);
    CHECK(a.gnss_altitude_ft == 5150);
    CHECK(a.direction_deg == 280);
    CHECK(a.speed_kt == 214);
    CHECK(a.vertical_rate_fpm == -1344);  // barometric first
    CHECK(a.integrity == 8);
    CHECK(a.signal_dbm == -72);
    CHECK(r.heard);
    CHECK(r.position_updated);
}

TEST_CASE("a light aircraft on 978 MHz with an emergency") {
    AircraftReport r;
    REQUIRE(read_csbee(csbee_line("#U:1A00001,2001009,N61ZP,1200,1,37.5,-122.25,0,0,0,0,0,0,1,8,0,"
                                  "2,-90,0,1"),
                       r) == Line::AIRCRAFT);
    CHECK(r.aircraft.source == Source::MHZ_978);
    CHECK(r.aircraft.address == 0xA00001);
    CHECK(r.aircraft.address_kind == 1);
    CHECK(r.aircraft.flags == (Aircraft::AIRBORNE | Aircraft::IDENT | Aircraft::EMERGENCY));
    CHECK((r.aircraft.known & (Aircraft::POSITION | Aircraft::SPEED)) == Aircraft::POSITION);
    CHECK(r.heard);
}

TEST_CASE("values the module calls invalid are left out") {
    AircraftReport r;
    REQUIRE(read_csbee(csbee_line("#A:ABCDEF,0,?,?,-1,0.00000,0.00000,0,0,0,0,0,0,0,0,0,-80,1,0,0"),
                       r) == Line::AIRCRAFT);
    CHECK(r.aircraft.known == Aircraft::INTEGRITY);
    CHECK(r.aircraft.category == 0);
    CHECK_FALSE(r.heard);
    CHECK_FALSE(r.position_updated);
}

TEST_CASE("an impossible position is left out") {
    AircraftReport r;
    std::string line = AIRLINER;
    line.replace(line.find("37.61878"), 8, "97.61878");
    REQUIRE(read_csbee(csbee_line(line), r) == Line::AIRCRAFT);
    CHECK((r.aircraft.known & Aircraft::POSITION) == 0);
    CHECK_FALSE(r.position_updated);
}

TEST_CASE("the three emergency squawk codes") {
    for (const char *code : {"7500", "7600", "7700"}) {
        AircraftReport r;
        std::string line = AIRLINER;
        line.replace(line.find(",1000,"), 6, std::string(",") + code + ",");
        read_csbee(csbee_line(line), r);
        CHECK((r.aircraft.flags & Aircraft::EMERGENCY) != 0);
    }
}

TEST_CASE("damaged lines are refused") {
    AircraftReport r;
    std::string good = csbee_line(AIRLINER);
    for (size_t i = 0; i < good.size(); i++) {
        std::string bad = good;
        bad[i] ^= 1;
        CHECK(read_csbee(bad, r) == Line::BAD);
        CHECK(read_csbee(good.substr(0, i), r) == Line::BAD);
    }
    CHECK(read_csbee(csbee_line("#A:3C65AC,0"), r) == Line::BAD);  // too few fields
}

TEST_CASE("other messages count as a sign of life") {
    AircraftReport r;
    CHECK(read_csbee(csbee_line("#S:3,106,150,20,15,3,5,4,20,13999415,13456"), r) == Line::OTHER);
}
