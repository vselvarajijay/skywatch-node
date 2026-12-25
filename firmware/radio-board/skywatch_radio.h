// Board settings for the Pico SDK: 12 MHz crystal and a W25Q16 flash chip.
#pragma once

#define PICO_BOOT_STAGE2_CHOOSE_W25Q080 1
#define PICO_FLASH_SPI_CLKDIV 4
#define PICO_FLASH_SIZE_BYTES (2 * 1024 * 1024)
#define PICO_RP2040_B0_SUPPORTED 0
#define PICO_RP2040_B1_SUPPORTED 0

// 96 MHz has no harmonic in the airband, in the oscillator's range or at 1090 MHz.
#define SYS_CLK_KHZ 96000
#define PLL_SYS_VCO_FREQ_HZ 1152000000
#define PLL_SYS_POSTDIV1 6
#define PLL_SYS_POSTDIV2 2
