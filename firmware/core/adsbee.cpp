#include "adsbee.h"

namespace skywatch {

namespace {

// The module's datasheet of 2026-12-14 says that it starts at 115200. Its newer firmware starts at
// 1000000, or at a rate that somebody has saved in it.
constexpr uint32_t START_BAUDS[] = {115200, 1000000, 921600};
constexpr uint32_t BAUD = 921600;
constexpr uint32_t RESET_MS = 10, BOOT_MS = 2000, REPLY_MS = 500;
constexpr uint32_t SILENCE_MS = 5000;  // it sends statistics every second
constexpr int MAX_TRIES = 9;  // three times at each rate

// From the module's datasheet, version 2026-12-14, chapter 3.
constexpr std::string_view COMMANDS[] = {
    "AT+LOG_LEVEL=SILENT\r",
    "AT+RX_ENABLE=1\r",
    "AT+SUBG_MODE=UAT_RX_NO_UPLINK\r",
    "AT+PROTOCOL_OUT=CONSOLE,CSBEE\r",
    "AT+BAUD_RATE=CONSOLE,921600\r",  // last: its reply still comes at the old rate
};

}  // namespace

void Adsbee::go(Step step, uint32_t now_ms, uint32_t wait_ms) {
    step_ = step;
    since_ms_ = now_ms;
    wait_ms_ = wait_ms;
}

void Adsbee::start(uint32_t now_ms) {
    port_.hold_in_reset(true);
    if (health_ != Health::FAULT) health_ = Health::STARTING;
    length_ = 0;
    line_too_long_ = false;
    go(Step::IN_RESET, now_ms, RESET_MS);
}

void Adsbee::restart(uint32_t now_ms) {
    health_ = Health::FAULT;  // until it sends a good line again
    restarts_++;
    start(now_ms);
}

void Adsbee::send_command(uint32_t now_ms) {
    if (command_ == 0) {
        port_.set_baud(START_BAUDS[baud_]);
        port_.write("\r");  // end whatever it made of a command at the wrong rate
        length_ = 0;
    }
    port_.write(COMMANDS[command_]);
    tries_++;
    go(Step::SETUP, now_ms, REPLY_MS);
}

void Adsbee::tick(uint32_t now_ms) {
    if (health_ == Health::OFF || now_ms - since_ms_ < wait_ms_) return;
    switch (step_) {
    case Step::IN_RESET:
        port_.hold_in_reset(false);
        go(Step::BOOTING, now_ms, BOOT_MS);
        break;
    case Step::BOOTING:
        command_ = 0;
        tries_ = 0;
        send_command(now_ms);
        break;
    case Step::SETUP:
        if (command_ == 0) baud_ = (baud_ + 1) % std::size(START_BAUDS);
        if (tries_ < MAX_TRIES)
            send_command(now_ms);
        else
            restart(now_ms);
        break;
    case Step::RUNNING:
        restart(now_ms);
        break;
    }
}

bool Adsbee::take(char byte, uint32_t now_ms) {
    if (byte != '\n' && byte != '\r') {
        if (length_ < line_.size())
            line_[length_++] = byte;
        else
            line_too_long_ = true;
        return false;
    }
    std::string_view line(line_.data(), length_);
    bool whole = length_ > 0 && !line_too_long_;
    length_ = 0;
    line_too_long_ = false;
    if (!whole) return false;

    if (step_ == Step::SETUP && line == "OK") {
        tries_ = 0;
        if (++command_ < std::size(COMMANDS)) {
            send_command(now_ms);
        } else {
            port_.set_baud(BAUD);
            go(Step::RUNNING, now_ms, SILENCE_MS);
        }
        return false;
    }
    if (step_ != Step::RUNNING) return false;
    Line kind = read_csbee(line, report_);
    if (kind == Line::BAD) return false;
    health_ = Health::WORKING;
    go(Step::RUNNING, now_ms, SILENCE_MS);
    return kind == Line::AIRCRAFT;
}

}  // namespace skywatch
