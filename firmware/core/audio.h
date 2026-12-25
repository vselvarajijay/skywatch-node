// Turns the receiver chip's 48 kHz sound into the 8 kHz ADPCM blocks that clients get.
#pragma once

#include "protocol.h"

namespace skywatch {

// Low-pass filter and take every sixth sample.
class Decimator {
public:
    Decimator();
    // True when `out` got a new sample.
    bool take(int16_t in, int16_t &out);

private:
    static constexpr size_t TAPS = 72, FACTOR = 6;
    std::array<float, TAPS> weights_{};
    std::array<float, 2 * TAPS> history_{};  // written twice, so that a filter run never wraps
    size_t at_ = 0, phase_ = 0;
};

// IMA ADPCM, four bits a sample. Each block can be decoded without the ones before it.
class AdpcmEncoder {
public:
    // Encode samples into `audio`, whose sequence number goes up by one each time.
    void encode(std::span<const int16_t, AUDIO_SAMPLES> samples, Audio &audio);

private:
    uint16_t sequence_ = 0;
    int predictor_ = 0, index_ = 0;
};

void decode_adpcm(const Audio &audio, std::span<int16_t, AUDIO_SAMPLES> samples);

}  // namespace skywatch
