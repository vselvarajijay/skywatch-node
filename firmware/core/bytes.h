// Little-endian reading and writing that never leaves the buffer.
#pragma once

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <span>

namespace skywatch {

using Bytes = std::span<const uint8_t>;

class Writer {
public:
    explicit Writer(std::span<uint8_t> buffer) : buffer_(buffer) {}

    void u8(uint32_t v) { put(v, 1); }
    void u16(uint32_t v) { put(v, 2); }
    void u32(uint32_t v) { put(v, 4); }
    void bytes(Bytes data) {
        for (uint8_t b : data) u8(b);
    }
    // Text in a field of fixed size, filled up with zeros.
    void text(const char *s, size_t size) {
        for (size_t i = 0, end = strnlen(s, size); i < size; i++) u8(i < end ? uint8_t(s[i]) : 0);
    }

    bool ok() const { return ok_; }
    Bytes written() const { return Bytes(buffer_).first(at_); }

private:
    void put(uint32_t v, size_t count) {
        if (at_ + count > buffer_.size()) {
            ok_ = false;
            return;
        }
        for (size_t i = 0; i < count; i++) buffer_[at_++] = uint8_t(v >> (8 * i));
    }

    std::span<uint8_t> buffer_;
    size_t at_ = 0;
    bool ok_ = true;
};

// Reading past the end gives zeros and sets ok() to false.
class Reader {
public:
    explicit Reader(Bytes data) : data_(data) {}

    uint8_t u8() { return uint8_t(get(1)); }
    uint16_t u16() { return uint16_t(get(2)); }
    uint32_t u32() { return get(4); }
    int8_t i8() { return int8_t(get(1)); }
    int16_t i16() { return int16_t(get(2)); }
    int32_t i32() { return int32_t(get(4)); }
    Bytes bytes(size_t count) {
        if (count > left()) {
            ok_ = false;
            count = left();
        }
        at_ += count;
        return data_.subspan(at_ - count, count);
    }

    size_t left() const { return data_.size() - at_; }
    bool ok() const { return ok_; }

private:
    uint32_t get(size_t count) {
        if (count > left()) {
            ok_ = false;
            at_ = data_.size();
            return 0;
        }
        uint32_t v = 0;
        for (size_t i = 0; i < count; i++) v |= uint32_t(data_[at_++]) << (8 * i);
        return v;
    }

    Bytes data_;
    size_t at_ = 0;
    bool ok_ = true;
};

}  // namespace skywatch
