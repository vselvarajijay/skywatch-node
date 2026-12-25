#include "fake.h"

#include "framing.h"

namespace skywatch {

std::string csbee_line(std::string text) {
    text += ',';
    uint16_t crc = crc16(Bytes(reinterpret_cast<const uint8_t *>(text.data()), text.size()));
    char end[8];
    snprintf(end, sizeof end, "%X", unsigned(uint16_t(crc << 8 | crc >> 8)));
    return text + end;
}

void FakeAdsbee::hold_in_reset(bool hold) {
    in_reset_ = hold;
    baud_ = start_baud;
    csbee_ = false;
}

void FakeAdsbee::write(std::string_view text) {
    if (in_reset_ || host_baud_ != baud_ || text == "\r") return;
    commands.emplace_back(text.substr(0, text.size() - 1));
    if (ignore_commands > 0) {
        ignore_commands--;
        return;
    }
    send("OK");
    if (text == "AT+PROTOCOL_OUT=CONSOLE,CSBEE\r") csbee_ = true;
    if (text == "AT+BAUD_RATE=CONSOLE,921600\r") baud_ = 921600;
}

void FakeAdsbee::send(const std::string &line) {
    if (in_reset_) return;
    output_ += host_baud_ == baud_ ? line + "\r\n" : std::string(line.size(), '\xA5');
}

}  // namespace skywatch
