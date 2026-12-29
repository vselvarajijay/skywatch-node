// The Bluetooth service that phones connect to. docs/protocol.md describes it. The main chip
// decides what each phone gets, see phone_link.h.
#pragma once

#include "phone_link.h"

namespace phones {

void start();      // before the Bluetooth task runs
void advertise();  // once the Bluetooth stack is ready
// The rest is for the main task only.
void put(const skywatch::PhonePacket &packet);
// Pass on what phones did and send them what waits. `tell` sends a message to the main chip.
void run(uint32_t now_ms, void (*tell)(skywatch::Bytes));

}  // namespace phones
