// Starts the ADSBee m1421 module, checks that it keeps working and restarts it if it stops.
#pragma once

#include "csbee.h"

namespace skywatch {

// The module's serial port and reset pin.
class AdsbeePort {
public:
    virtual ~AdsbeePort() = default;
    virtual void hold_in_reset(bool hold) = 0;
    virtual void set_baud(uint32_t baud) = 0;  // after everything written has been sent
    virtual void write(std::string_view text) = 0;
};

class Adsbee {
public:
    explicit Adsbee(AdsbeePort &port) : port_(port) {}

    void start(uint32_t now_ms);
    // Take one received byte. True when it completed an aircraft report, which is in report().
    bool take(char byte, uint32_t now_ms);
    void tick(uint32_t now_ms);

    const AircraftReport &report() const { return report_; }
    Health health() const { return health_; }
    uint32_t restarts() const { return restarts_; }

private:
    enum class Step { IN_RESET, BOOTING, SETUP, RUNNING };

    void go(Step step, uint32_t now_ms, uint32_t wait_ms);
    void send_command(uint32_t now_ms);
    void restart(uint32_t now_ms);

    AdsbeePort &port_;
    Step step_ = Step::IN_RESET;
    Health health_ = Health::OFF;
    uint32_t since_ms_ = 0, wait_ms_ = 0;
    size_t command_ = 0;
    size_t baud_ = 0;  // which of the rates it may start at
    int tries_ = 0;
    uint32_t restarts_ = 0;
    std::array<char, 256> line_{};
    size_t length_ = 0;
    bool line_too_long_ = false;
    AircraftReport report_;
};

}  // namespace skywatch
