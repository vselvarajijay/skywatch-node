// Drone Remote ID, ASTM F3411, as broadcast over Bluetooth and Wi-Fi.
#pragma once

#include "protocol.h"

namespace skywatch {

constexpr size_t REMOTE_ID_MESSAGE = 25;

// Find the Remote ID message or message pack in what a radio received. Empty if there is none.
Bytes remote_id_in_bluetooth(Bytes advertising_data);
Bytes remote_id_in_wifi(Bytes frame, Link &link);

struct DroneUpdate {
    bool any = false, position = false;
};

// Add what a message or message pack says to `drone`.
DroneUpdate read_remote_id(Bytes messages, Drone &drone);

}  // namespace skywatch
