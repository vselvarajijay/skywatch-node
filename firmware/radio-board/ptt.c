#include "ptt.h"

void ptt_init(ptt_t *ptt) { *ptt = (ptt_t){.state = PTT_IDLE}; }

uint16_t ptt_arm(ptt_t *ptt, uint32_t now_ms, uint16_t random) {
    if (ptt->state != PTT_IDLE) return 0;
    uint16_t token = random ? random : 1;
    if (token == ptt->token) token = token == 0xFFFF ? 1 : token + 1;  // never the last one again
    ptt->token = token;
    ptt->state = PTT_ARMED;
    ptt->since_ms = now_ms;
    return token;
}

bool ptt_hold(ptt_t *ptt, uint32_t now_ms, uint16_t token) {
    if (ptt->state == PTT_IDLE || token != ptt->token) return false;
    if (ptt->state == PTT_ARMED) {
        if (now_ms - ptt->since_ms >= PTT_ARM_MS) return false;
        if (ptt->has_keyed && now_ms - ptt->released_ms < PTT_REST_MS) return false;
        ptt->state = PTT_KEYED;
        ptt->since_ms = now_ms;
        ptt->has_keyed = true;
    } else if (now_ms - ptt->last_hold_ms >= PTT_HOLD_MS) {
        return false;  // too late, even if ptt_update has not noticed yet
    }
    ptt->last_hold_ms = now_ms;
    return true;
}

void ptt_release(ptt_t *ptt, uint32_t now_ms) {
    if (ptt->state == PTT_KEYED) ptt->released_ms = now_ms;
    ptt->state = PTT_IDLE;
}

bool ptt_update(ptt_t *ptt, uint32_t now_ms, bool connected) {
    bool expired =
        (ptt->state == PTT_ARMED && now_ms - ptt->since_ms >= PTT_ARM_MS) ||
        (ptt->state == PTT_KEYED && (now_ms - ptt->last_hold_ms >= PTT_HOLD_MS ||
                                     now_ms - ptt->since_ms >= PTT_LIMIT_MS));
    if (expired || !connected) ptt_release(ptt, now_ms);
    return ptt->state == PTT_KEYED;
}
