// Register values for the Si5351A clock chip. Skyworks AN619.
#pragma once

#include "bytes.h"

#include <array>

namespace skywatch::si5351 {

constexpr uint8_t ADDRESS = 0x60;
constexpr uint8_t STATUS = 0;  // bit 7 is set while the chip starts

struct Write {
    uint8_t reg, value;
};
constexpr Write ALL_OFF = {3, 0xFF};
constexpr size_t WRITE_COUNT = 39;

// Output 0 at `oscillator_hz` for the mixer, output 1 at 32.768 kHz for the receiver chip.
std::array<Write, WRITE_COUNT> setup(uint32_t oscillator_hz);

}  // namespace skywatch::si5351
