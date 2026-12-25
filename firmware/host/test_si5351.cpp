#include <doctest/doctest.h>

#include <cmath>
#include <map>

#include "si5351.h"

using namespace skywatch;

namespace {

// Work the ratio back out of the registers, as in Skyworks AN619.
double ratio(const std::map<int, int> &r, int reg) {
    auto at = [&](int i) { return uint32_t(r.at(reg + i)); };
    if ((at(2) & 0x0C) == 0x0C) return 4;
    double p3 = (at(5) >> 4) << 16 | at(0) << 8 | at(1);
    double p1 = (at(2) & 3) << 16 | at(3) << 8 | at(4);
    double p2 = (at(5) & 15) << 16 | at(6) << 8 | at(7);
    return (p1 + 512 + p2 / p3) / 128;
}

}  // namespace

TEST_CASE("every airband channel's oscillator frequency") {
    for (uint32_t channel = 118000000; channel <= 137000000; channel += 25000 / 3) {
        uint32_t wanted = channel + 21400000;
        std::map<int, int> registers;
        for (auto w : si5351::tune(wanted)) registers[w.reg] = w.value;
        double vco = 27e6 * ratio(registers, 26);
        CHECK(vco >= 600e6);
        CHECK(vco <= 900e6);
        // The chip's fractions allow steps of 27 MHz / 1048575 / 6.
        CHECK(std::abs(vco / ratio(registers, 42) - wanted) < 4.3);
    }
}

TEST_CASE("the receiver chip's 32.768 kHz clock") {
    std::map<int, int> registers;
    for (auto w : si5351::setup()) registers[w.reg] = w.value;
    CHECK((registers[52] & 0x70) == 0x70);  // divide by 128
    double hz = 27e6 * ratio(registers, 34) / ratio(registers, 50) / 128;
    CHECK(hz == doctest::Approx(32768).epsilon(1e-8));
}

TEST_CASE("changing the channel leaves the receiver chip's clock alone") {
    std::map<int, int> before;
    for (auto w : si5351::setup()) before[w.reg] = w.value;
    CHECK((before[3] & 2) == 0);     // its output is on
    CHECK((before[3] & 1) == 1);     // the mixer's is not
    for (uint32_t oscillator : {139400000, 158400000}) {
        for (auto w : si5351::tune(oscillator)) {
            if (w.reg == 3) CHECK((w.value & 3) == 1);
            if (w.reg == 177) CHECK(w.value == 0x20);  // PLL A only
            bool shared = w.reg == 3 || w.reg == 177;
            CHECK((shared || (w.reg >= 26 && w.reg < 34) || (w.reg >= 42 && w.reg < 50)));
        }
    }
    CHECK((si5351::MIXER_ON.value & 3) == 0);
}
