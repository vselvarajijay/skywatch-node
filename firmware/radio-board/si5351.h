// Si5351A clock chip. Output 0 is the local oscillator, output 1 is the receiver chip's
// 32.768 kHz clock. Registers and equations: Skyworks AN619. No hardware access here.
#pragma once

#include <stddef.h>
#include <stdint.h>

#define SI5351_ADDRESS 0x60
#define SI5351_STATUS 0  // bit 7 is set while the chip starts

typedef struct {
    uint8_t reg, value;
} si5351_write_t;

#define SI5351_WRITES 40

// Fill in the register writes for this oscillator frequency and return how many there are.
size_t si5351_setup(uint32_t oscillator_hz, si5351_write_t writes[SI5351_WRITES]);
#define SI5351_ALL_OFF ((si5351_write_t){3, 0xFF})
