#include "si5351.h"

namespace skywatch::si5351 {

namespace {

constexpr uint32_t CRYSTAL_HZ = 27000000;
constexpr uint32_t REFERENCE_VCO_HZ = 32768u * 128 * 200;  // R divider 128, main divider 200
constexpr uint64_t MAX_DENOMINATOR = 1048575;

struct Ratio {
    uint32_t whole, num, den;
};

// a / b as a whole number and the nearest fraction with a denominator the chip can hold.
Ratio nearest(uint64_t a, uint64_t b) {
    uint64_t n = a % b, d = b, p0 = 0, q0 = 1, p1 = 1, q1 = 0;
    if (n == 0) return {uint32_t(a / b), 0, 1};
    while (d) {  // continued fraction
        uint64_t k = n / d, q2 = q0 + k * q1;
        if (q2 > MAX_DENOMINATOR) break;
        uint64_t p2 = p0 + k * p1, rest = n - k * d;
        p0 = p1, q0 = q1, p1 = p2, q1 = q2, n = d, d = rest;
    }
    return {uint32_t(a / b), uint32_t(p1), uint32_t(q1)};
}

// Write a ratio to the eight registers from `write` on.
void put_ratio(Write *write, uint8_t reg, Ratio r, uint32_t flags) {
    uint32_t part = uint32_t(128ull * r.num / r.den);
    uint32_t p1 = 128 * r.whole + part - 512, p2 = 128 * r.num - r.den * part, p3 = r.den;
    if (flags & 0x0C) p1 = 0, p2 = 0, p3 = 1;  // divide by 4 has its own setting
    for (uint32_t value : {p3 >> 8, p3, flags | (p1 >> 16 & 3), p1 >> 8, p1,
                           (p3 >> 16 & 15) << 4 | (p2 >> 16 & 15), p2 >> 8, p2})
        *write++ = {reg++, uint8_t(value)};
}

}  // namespace

std::array<Write, 23> setup() {
    std::array<Write, 23> writes = {{
        ALL_OFF,
        {183, 0xD2},  // 10 pF, what the crystal needs
        // Output 0 at full drive for the mixer, output 1 from PLL B at the lowest drive, 2 off
        {16, 0x4F},
        {17, 0x6C},
        {18, 0x80},
    }};
    put_ratio(&writes[5], 34, nearest(REFERENCE_VCO_HZ, CRYSTAL_HZ), 0);
    put_ratio(&writes[13], 50, {200, 0, 1}, 0x70);
    writes[21] = {177, 0x80};  // reset PLL B
    writes[22] = {3, 0xFD};    // output 1 on
    return writes;
}

std::array<Write, 18> tune(uint32_t oscillator_hz) {
    // The internal oscillator must stay within 600 to 900 MHz. Only divide-by-4 is allowed
    // above 150 MHz.
    uint32_t divider = oscillator_hz > 150000000 ? 4 : 6;
    std::array<Write, 18> writes{};
    writes[0] = {3, 0xFD};  // output 0 off
    put_ratio(&writes[1], 26, nearest(uint64_t(oscillator_hz) * divider, CRYSTAL_HZ), 0);
    put_ratio(&writes[9], 42, {divider, 0, 1}, divider == 4 ? 0x0C : 0);
    writes[17] = {177, 0x20};  // reset PLL A
    return writes;
}

}  // namespace skywatch::si5351
