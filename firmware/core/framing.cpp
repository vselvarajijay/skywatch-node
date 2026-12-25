#include "framing.h"

namespace skywatch {

uint16_t crc16(Bytes data) {
    uint16_t crc = 0xFFFF;
    for (uint8_t byte : data) {
        uint8_t x = uint8_t(crc >> 8) ^ byte;
        x = uint8_t(x ^ x >> 4);
        crc = uint16_t(crc << 8 ^ x << 12 ^ x << 5 ^ x);
    }
    return crc;
}

Bytes encode_frame(Bytes message, std::span<uint8_t> frame) {
    if (message.size() > MAX_MESSAGE || frame.size() < message.size() + 6) return {};
    uint16_t crc = crc16(message);
    size_t total = message.size() + 2, out = 1, marker = 0;
    for (size_t i = 0; i < total; i++) {
        uint8_t byte = i < message.size() ? message[i] : uint8_t(crc >> 8 * (i - message.size()));
        if (byte != 0) frame[out++] = byte;
        if (byte == 0 || out - marker == 255) {
            frame[marker] = uint8_t(out - marker);
            marker = out++;
        }
    }
    frame[marker] = uint8_t(out - marker);
    frame[out++] = 0;
    return Bytes(frame).first(out);
}

Bytes FrameReader::take(uint8_t byte) {
    if (byte != 0) {
        if (count_ < buffer_.size())
            buffer_[count_++] = byte;
        else
            too_long_ = true;
        return {};
    }
    size_t end = count_, out = 0;
    bool good = !too_long_ && end > 0;
    count_ = 0;
    too_long_ = false;
    if (end == 0) return {};  // two end markers in a row are fine
    for (size_t at = 0; good && at < end;) {
        size_t run = buffer_[at++];
        if (at + run - 1 > end) {
            good = false;
            break;
        }
        for (size_t i = 1; i < run; i++) buffer_[out++] = buffer_[at++];
        if (run < 255 && at < end) buffer_[out++] = 0;
    }
    if (good && out >= 4) {
        Bytes message = Bytes(buffer_).first(out - 2);
        uint16_t crc = uint16_t(buffer_[out - 2] | buffer_[out - 1] << 8);
        if (crc == crc16(message) && message.size() == size_t(2) + message[1]) return message;
    }
    bad_++;
    return {};
}

}  // namespace skywatch
