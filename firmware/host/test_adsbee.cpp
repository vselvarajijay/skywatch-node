#include <doctest/doctest.h>

#include "adsbee.h"
#include "fake.h"

using namespace skywatch;

namespace {

struct Bench {
    FakeAdsbee module;
    Adsbee adsbee{module};
    uint32_t now = 0;
    int reports = 0;

    Bench() { adsbee.start(0); }
    // Run in 10 ms steps, with the module's statistics once a second.
    void run(uint32_t ms, bool alive = true) {
        for (uint32_t end = now + ms; now < end;) {
            now += 10;
            if (alive && now % 1000 == 0 && module.reporting())
                module.send(csbee_line("#S:3,0,0,0,0,0,0,0,0,0,0"));
            for (char c : module.output()) reports += adsbee.take(c, now);
            adsbee.tick(now);
        }
    }
};

}  // namespace

TEST_CASE("sets the module up and reports it working") {
    Bench b;
    CHECK(b.adsbee.health() == Health::STARTING);
    b.run(4000);
    CHECK(b.module.reporting());
    CHECK(b.adsbee.health() == Health::WORKING);
    CHECK(b.adsbee.restarts() == 0);
    CHECK(b.module.commands.size() == 5);
    CHECK(b.module.commands.back() == "AT+BAUD_RATE=CONSOLE,921600");

    b.module.send(csbee_line("#A:ABCDEF,1,?,?,1,0,0,0,0,0,0,0,0,0,0,0,-80,1,1,0"));
    b.run(10);
    CHECK(b.reports == 1);
    CHECK(b.adsbee.report().aircraft.address == 0xABCDEF);
}

TEST_CASE("repeats a command the module missed") {
    Bench b;
    b.module.ignore_commands = 2;
    b.run(6000);
    CHECK(b.adsbee.health() == Health::WORKING);
    CHECK(b.adsbee.restarts() == 0);
}

TEST_CASE("finds the baud rate the module starts at") {
    for (uint32_t baud : {115200, 1000000, 921600}) {
        Bench b;
        b.module.start_baud = baud;
        b.run(5000);
        CHECK(b.adsbee.health() == Health::WORKING);
        CHECK(b.adsbee.restarts() == 0);
        CHECK(b.module.commands.size() == 5);
    }
}

TEST_CASE("restarts a module that never answers, until it does") {
    Bench b;
    b.module.ignore_commands = 4;  // it is asked three times at the right rate before each restart
    b.run(7000);
    CHECK(b.adsbee.health() == Health::FAULT);
    CHECK(b.adsbee.restarts() >= 1);
    b.run(15000);
    CHECK(b.adsbee.health() == Health::WORKING);
}

TEST_CASE("restarts a module that goes silent") {
    Bench b;
    b.run(5000);
    REQUIRE(b.adsbee.health() == Health::WORKING);
    b.run(6000, false);
    CHECK(b.adsbee.health() == Health::FAULT);
    CHECK(b.adsbee.restarts() == 1);
    b.run(5000);
    CHECK(b.adsbee.health() == Health::WORKING);
}

TEST_CASE("survives a line that is too long") {
    Bench b;
    b.run(4000);
    b.module.send(std::string(1000, 'x'));
    b.module.send(csbee_line("#A:ABCDEF,1,?,?,1,0,0,0,0,0,0,0,0,0,0,0,-80,1,1,0"));
    b.run(10);
    CHECK(b.reports == 1);
}
