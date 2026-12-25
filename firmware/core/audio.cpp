#include "audio.h"

#include <cmath>
#include <numbers>

namespace skywatch {

namespace {

constexpr int16_t STEPS[89] = {
    7,     8,     9,     10,    11,    12,    13,    14,    16,    17,    19,    21,    23,
    25,    28,    31,    34,    37,    41,    45,    50,    55,    60,    66,    73,    80,
    88,    97,    107,   118,   130,   143,   157,   173,   190,   209,   230,   253,   279,
    307,   337,   371,   408,   449,   494,   544,   598,   658,   724,   796,   876,   963,
    1060,  1166,  1282,  1411,  1552,  1707,  1878,  2066,  2272,  2499,  2749,  3024,  3327,
    3660,  4026,  4428,  4871,  5358,  5894,  6484,  7132,  7845,  8630,  9493,  10442, 11487,
    12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767};
constexpr int INDEX_CHANGE[8] = {-1, -1, -1, -1, 2, 4, 6, 8};

void apply(int code, int &predictor, int &index) {
    int step = STEPS[index];
    int change = step >> 3;
    if (code & 4) change += step;
    if (code & 2) change += step >> 1;
    if (code & 1) change += step >> 2;
    predictor = std::clamp(predictor + (code & 8 ? -change : change), -32768, 32767);
    index = std::clamp(index + INDEX_CHANGE[code & 7], 0, 88);
}

}  // namespace

Decimator::Decimator() {
    // A Hamming-windowed low-pass filter: 3.4 kHz at 48 kHz.
    constexpr float cutoff = 3400.0f / 48000.0f, pi = std::numbers::pi_v<float>;
    float sum = 0;
    for (size_t i = 0; i < TAPS; i++) {
        float x = float(i) - (TAPS - 1) / 2.0f;  // never 0, as there is an even number of taps
        float window = 0.54f - 0.46f * std::cos(2 * pi * float(i) / (TAPS - 1));
        weights_[i] = std::sin(2 * pi * cutoff * x) / (pi * x) * window;
        sum += weights_[i];
    }
    for (float &w : weights_) w /= sum;
}

bool Decimator::take(int16_t in, int16_t &out) {
    history_[at_] = history_[at_ + TAPS] = in;
    at_ = (at_ + 1) % TAPS;
    if (++phase_ < FACTOR) return false;
    phase_ = 0;
    float sum = 0;
    for (size_t i = 0; i < TAPS; i++) sum += weights_[i] * history_[at_ + i];
    out = int16_t(std::lround(std::clamp(sum, -32768.0f, 32767.0f)));
    return true;
}

void AdpcmEncoder::encode(std::span<const int16_t, AUDIO_SAMPLES> samples, Audio &audio) {
    audio.sequence = sequence_++;
    audio.predictor = int16_t(predictor_);
    audio.step_index = uint8_t(index_);
    for (size_t i = 0; i < samples.size(); i++) {
        int step = STEPS[index_], difference = samples[i] - predictor_, code = 0;
        if (difference < 0) code = 8, difference = -difference;
        if (difference >= step) code |= 4, difference -= step;
        if (difference >= step >> 1) code |= 2, difference -= step >> 1;
        if (difference >= step >> 2) code |= 1;
        apply(code, predictor_, index_);
        if (i % 2 == 0)
            audio.data[i / 2] = uint8_t(code);  // the earlier sample is in the low half
        else
            audio.data[i / 2] |= uint8_t(code << 4);
    }
}

void decode_adpcm(const Audio &audio, std::span<int16_t, AUDIO_SAMPLES> samples) {
    int predictor = audio.predictor, index = std::min<int>(audio.step_index, 88);
    for (size_t i = 0; i < samples.size(); i++) {
        apply(audio.data[i / 2] >> (i % 2 ? 4 : 0) & 0xF, predictor, index);
        samples[i] = int16_t(predictor);
    }
}

}  // namespace skywatch
