// Tower and handheld audio at 48 kHz, all clocked from the board's own crystal.
#pragma once

#include <stdbool.h>
#include <stdint.h>

void audio_init(void);
void audio_task(void);
void audio_mute_tower(bool on);  // while the user's radio transmits

typedef struct {
    bool streaming;
    uint64_t time_us;   // board clock when the last frame was taken
    uint64_t frames;    // stereo frames sent since the computer opened the stream
    uint64_t dropped;   // frames lost since then because the computer was not reading
} audio_sync_t;

audio_sync_t audio_sync(void);
void audio_stream_opened(bool on);
