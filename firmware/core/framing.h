// Messages on a serial line. docs/protocol.md describes the format.
#pragma once

#include <array>

#include "bytes.h"

namespace skywatch {

// CRC-16/CCITT-FALSE.
uint16_t crc16(Bytes data);

constexpr size_t MAX_MESSAGE = 2 + 255;
constexpr size_t MAX_FRAME = MAX_MESSAGE + 2 + 3 + 1;  // checksum, COBS overhead, end marker

// Return the frame, or nothing if it does not fit.
Bytes encode_frame(Bytes message, std::span<uint8_t> frame);

class FrameReader {
public:
    // Take one byte. Returns a whole message when this byte completes a good one. The message
    // stays valid until the next call.
    Bytes take(uint8_t byte);

    uint32_t bad_frames() const { return bad_; }

private:
    std::array<uint8_t, MAX_FRAME> buffer_{};
    size_t count_ = 0;
    bool too_long_ = false;
    uint32_t bad_ = 0;
};

}  // namespace skywatch
