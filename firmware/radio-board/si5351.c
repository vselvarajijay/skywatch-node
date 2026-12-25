#include "si5351.h"

#define CRYSTAL_HZ 27000000u
#define REFERENCE_VCO_HZ (32768u * 128u * 200u)  // R divider 128, main divider 200
#define MAX_DENOMINATOR 1048575u

typedef struct {
    uint32_t whole, num, den;
} ratio_t;

// a / b as a whole number and the nearest fraction with a denominator the chip can hold.
static ratio_t nearest(uint64_t a, uint64_t b) {
    ratio_t r = {(uint32_t)(a / b), 0, 1};
    uint64_t n = a % b, d = b, p0 = 0, q0 = 1, p1 = 1, q1 = 0;
    if (n == 0) return r;
    while (d) {  // continued fraction
        uint64_t k = n / d, q2 = q0 + k * q1;
        if (q2 > MAX_DENOMINATOR) break;
        uint64_t p2 = p0 + k * p1, rest = n - k * d;
        p0 = p1, q0 = q1, p1 = p2, q1 = q2, n = d, d = rest;
    }
    r.num = (uint32_t)p1, r.den = (uint32_t)q1;
    return r;
}

static size_t put(si5351_write_t *w, uint8_t reg, uint8_t value) {
    *w = (si5351_write_t){reg, value};
    return 1;
}

static size_t put_ratio(si5351_write_t *w, uint8_t reg, ratio_t r, uint8_t flags) {
    uint32_t part = (uint32_t)(128ull * r.num / r.den);
    uint32_t p1 = 128 * r.whole + part - 512, p2 = 128 * r.num - r.den * part, p3 = r.den;
    if (flags & 0x0C) p1 = 0, p2 = 0, p3 = 1;  // divide by 4 has its own setting
    const uint8_t values[8] = {
        p3 >> 8, p3, flags | (p1 >> 16 & 3), p1 >> 8, p1,
        (p3 >> 16 & 15) << 4 | (p2 >> 16 & 15), p2 >> 8, p2,
    };
    for (uint8_t i = 0; i < 8; i++) put(w + i, reg + i, values[i]);
    return 8;
}

size_t si5351_setup(uint32_t oscillator_hz, si5351_write_t w[SI5351_WRITES]) {
    // The internal oscillator must stay within 600 to 900 MHz. Only divide-by-4 is allowed
    // above 150 MHz.
    uint32_t divider = oscillator_hz > 150000000u ? 4 : 6;
    size_t n = 0;
    n += put(w + n, 3, 0xFF);           // outputs off
    n += put(w + n, 183, 0xD2);         // 10 pF, what the crystal needs
    n += put_ratio(w + n, 26, nearest((uint64_t)oscillator_hz * divider, CRYSTAL_HZ), 0);
    n += put_ratio(w + n, 42, (ratio_t){divider, 0, 1}, divider == 4 ? 0x0C : 0);
    n += put_ratio(w + n, 34, nearest(REFERENCE_VCO_HZ, CRYSTAL_HZ), 0);
    n += put_ratio(w + n, 50, (ratio_t){200, 0, 1}, 0x70);
    // Output 0 at full drive for the mixer, output 1 from PLL B at the lowest drive, 2 off.
    n += put(w + n, 16, 0x4F);
    n += put(w + n, 17, 0x6C);
    n += put(w + n, 18, 0x80);
    n += put(w + n, 177, 0xA0);         // reset both PLLs
    n += put(w + n, 3, 0xFC);           // outputs 0 and 1 on
    return n;
}
