// Register values for the Si5351A clock chip. Skyworks AN619.
#pragma once

#include "bytes.h"

#include <array>

namespace skywatch::si5351 {

constexpr uint8_t ADDRESS = 0x60;
constexpr uint8_t STATUS = 0;
constexpr uint8_t STARTING = 0x80, UNLOCKED_A = 0x20, UNLOCKED_B = 0x40;  // bits of STATUS

struct Write {
    uint8_t reg, value;
};
constexpr Write ALL_OFF = {3, 0xFF};
constexpr Write MIXER_ON = {3, 0xFC};  // and the receiver chip's clock stays on

// Once, before the receiver chip starts: its 32.768 kHz on output 1. The mixer's output is off.
std::array<Write, 23> setup();
// For every channel: output 0 at `oscillator_hz` for the mixer. The receiver chip's clock keeps
// running. Send MIXER_ON when UNLOCKED_A clears.
std::array<Write, 18> tune(uint32_t oscillator_hz);

}  // namespace skywatch::si5351
