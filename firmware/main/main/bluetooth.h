// The Bluetooth service that phones connect to. docs/protocol.md describes it.
#pragma once

#include "receiver.h"

namespace bluetooth {

constexpr size_t CLIENTS = 3;
static_assert(CLIENTS < skywatch::Receiver::MAX_CLIENTS);  // client 0 is USB

void start();
// Handle what clients did, and send what waits for them. Call from the main task.
void run(skywatch::Receiver &receiver);
bool connected();

}  // namespace bluetooth
