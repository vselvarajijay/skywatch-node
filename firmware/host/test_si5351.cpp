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
        for (auto w : si5351::setup(wanted)) registers[w.reg] = w.value;
        double vco = 27e6 * ratio(registers, 26);
        CHECK(vco >= 600e6);
        CHECK(vco <= 900e6);
        // The chip's fractions allow steps of 27 MHz / 1048575 / 6.
        CHECK(std::abs(vco / ratio(registers, 42) - wanted) < 4.3);
    }
}

TEST_CASE("the receiver chip's 32.768 kHz clock") {
    std::map<int, int> registers;
    for (auto w : si5351::setup(150000000)) registers[w.reg] = w.value;
    CHECK((registers[52] & 0x70) == 0x70);  // divide by 128
    double hz = 27e6 * ratio(registers, 34) / ratio(registers, 50) / 128;
    CHECK(hz == doctest::Approx(32768).epsilon(1e-8));
}
