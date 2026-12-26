// C5 development kit measurements. Built only in a bench profile and in the host tests.
#pragma once

#include <array>
#include <atomic>
#include <string_view>

#include "protocol.h"

namespace skywatch::bench {

struct Profile {
    bool wifi = false, bluetooth = false, vary = false;
    uint8_t fixed = 0;
    bool equal = false;
};

constexpr Profile profile(std::string_view name) {
    if (name == "ble") return {.bluetooth = true};
    bool both = name.starts_with("both-");
    if (!both && !name.starts_with("wifi-")) return {};
    std::string_view schedule = name.substr(5);
    if (schedule == "equal") return {.wifi = true, .bluetooth = both, .equal = true};
    if (schedule == "hop" || schedule == "vary") return {true, both, schedule == "vary"};
    // Only the channels in the production schedule are available as fixed controls.
    if (schedule == "1") return {true, both, false, 1};
    if (schedule == "6") return {true, both, false, 6};
    if (schedule == "11") return {true, both, false, 11};
    if (schedule == "44") return {true, both, false, 44};
    if (schedule == "149") return {true, both, false, 149};
    return {};
}

constexpr std::array<uint32_t, 5> TRIAL_MS = {140, 220, 240, 240, 220};

// Bench only. Visit the same five channels once per sweep. Leave 20 ms of a
// 1040 ms dwell for the illustrative guard in the offline model.
constexpr uint8_t EQUAL_CHANNELS[] = {6, 149, 44, 1, 11};
constexpr uint32_t EQUAL_MS = 1040;

struct Schedule {
    Profile mode;
    size_t slot = 0, sweep = 0;
    bool fixed_set = false;

    bool pending() const { return mode.wifi && !fixed_set; }
    uint32_t dwell(uint32_t normal_ms) const {
        if (mode.equal) return EQUAL_MS;
        return mode.vary ? TRIAL_MS[sweep] : normal_ms;
    }

    // Retry a failed fixed channel on the next tick interval. The production schedule
    // advances on failed hops too. Give each *complete* sweep the same trial dwell.
    template <size_t N, class Tune>
    bool visit(const uint8_t (&channels)[N], uint32_t dwell_ms, Tune tune) {
        if (mode.fixed) {
            fixed_set = tune(mode.fixed, 0);
            return fixed_set;
        }
        if (mode.equal) {
            bool ok = tune(EQUAL_CHANNELS[slot], dwell_ms);
            slot = (slot + 1) % std::size(EQUAL_CHANNELS);
            return ok;
        }
        bool ok = tune(channels[slot], dwell_ms);
        slot = (slot + 1) % N;
        if (!slot) sweep = (sweep + 1) % TRIAL_MS.size();
        return ok;
    }
};

// Wi-Fi sources use packet metadata, never the last requested channel.
// BLE advertising reports use the actual primary PHY.
enum Source : uint8_t { W1, W6, W11, W44, W149, W_OTHER, BLE_1M, BLE_CODED, BLE_OTHER, COUNT };
constexpr const char *NAMES[COUNT] = {"w1", "w6", "w11", "w44", "w149", "w?", "b1", "bc", "b?"};

constexpr Source wifi_source(uint8_t channel) {
    switch (channel) {
        case 1: return W1;
        case 6: return W6;
        case 11: return W11;
        case 44: return W44;
        case 149: return W149;
        default: return W_OTHER;
    }
}

// The decoder returns a view into the same packet. The Remote ID counter immediately
// precedes the returned payload in BLE service data, Wi-Fi beacons and NAN frames.
inline int counter(Bytes packet, Bytes payload) {
    if (payload.empty() || payload.data() <= packet.data() ||
        payload.data() + payload.size() > packet.data() + packet.size()) return -1;
    return payload.data()[-1];
}

struct Event {
    int64_t received_us;
    Source source;
    int counter;
};

struct Counts {
    std::atomic<uint32_t> callbacks{}, payloads{}, queue_drops{}, accepted{}, uart_errors{};
};

#ifdef SKYWATCH_C5_BENCH
constexpr Profile MODE = profile(SKYWATCH_C5_BENCH);
static_assert(MODE.wifi || MODE.bluetooth);
struct Fragments {
    std::atomic<uint32_t> incomplete{}, replaced{}, overflow{}, truncated{};
};

extern Counts counts[COUNT];
extern Fragments fragments;

void start();
bool tune(uint8_t requested, uint32_t dwell_ms);
void status(bool bluetooth_ok);
void delivered(Event event, Link link, int rssi, bool accepted);
#endif

}  // namespace skywatch::bench
