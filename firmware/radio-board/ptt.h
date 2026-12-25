// Push-to-talk rules. No hardware access, so tests can run this on any computer.
//
// The board cannot transmit. This decides whether to close an isolated contact on the user's own
// radio. Behind it, a hardware timer opens the contact after about 27 seconds whatever this
// code does.
#pragma once

#include <stdbool.h>
#include <stdint.h>

#define PTT_ARM_MS 10000     // a token must be used within this time
#define PTT_HOLD_MS 300      // the computer must repeat "hold" at least this often
#define PTT_LIMIT_MS 20000   // the longest transmission, shorter than the hardware timer
#define PTT_REST_MS 1000     // pause that lets the hardware timer reset

typedef enum { PTT_IDLE, PTT_ARMED, PTT_KEYED } ptt_state_t;

typedef struct {
    ptt_state_t state;
    uint16_t token;
    uint32_t since_ms;      // when this state began
    uint32_t last_hold_ms;
    uint32_t released_ms;
    bool has_keyed;
} ptt_t;

void ptt_init(ptt_t *ptt);
// Issue a token for one transmission. Returns 0 if one is already armed or keyed.
uint16_t ptt_arm(ptt_t *ptt, uint32_t now_ms, uint16_t random);
// Start or continue the transmission this token belongs to.
bool ptt_hold(ptt_t *ptt, uint32_t now_ms, uint16_t token);
void ptt_release(ptt_t *ptt, uint32_t now_ms);
// Call often. Returns whether the contact may be closed now. connected: the USB port is open.
bool ptt_update(ptt_t *ptt, uint32_t now_ms, bool connected);
