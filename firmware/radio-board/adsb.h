// The ADS-B module: start it, set it up, and pass its data to the second USB serial port.
#pragma once

#include <stdbool.h>
#include <stdint.h>

void adsb_init(void);
void adsb_task(void);
void adsb_restart(void);
void adsb_hold(void);              // keep the module in reset, for another receiver on J5
void adsb_bootloader(void);        // restart it ready for a module firmware update
void adsb_set_baud(uint32_t baud);
uint32_t adsb_bytes(void);
