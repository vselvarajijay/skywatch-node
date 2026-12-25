// The text lines the ADSBee module sends, protocol version 3. From section 4.2 of its
// datasheet, version 2026-12-14.
#pragma once

#include <optional>
#include <string_view>

#include "protocol.h"

namespace skywatch {

struct AircraftReport {
    Aircraft aircraft;
    bool heard = false;             // in the last second, and not only remembered
    bool position_updated = false;  // in the last second
};

enum class Line { AIRCRAFT, OTHER, BAD };

// Read one line without its line ending. Fills in `report` for an aircraft. OTHER is any other
// message with a good checksum.
Line read_csbee(std::string_view line, AircraftReport &report);

}  // namespace skywatch
