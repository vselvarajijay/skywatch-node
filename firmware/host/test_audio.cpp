#include <doctest/doctest.h>

#include <cmath>
#include <vector>

#include "audio.h"

using namespace skywatch;

static std::vector<int16_t> tone(double hz, double rate, size_t count, double level) {
    std::vector<int16_t> samples(count);
    for (size_t i = 0; i < count; i++) samples[i] = int16_t(level * std::sin(2 * M_PI * hz * double(i) / rate));
    return samples;
}

static double gain_db(double hz) {
    Decimator decimator;
    double sum = 0;
    int count = 0;
    for (int16_t in : tone(hz, 48000, 48000, 10000)) {
        int16_t out;
        if (!decimator.take(in, out)) continue;
        if (++count > 100) sum += double(out) * out;
    }
    CHECK(count == 8000);
    return 10 * std::log10(sum / (count - 100) / (10000.0 * 10000 / 2) + 1e-12);
}

TEST_CASE("the decimator passes speech and stops what would fold into it") {
    for (double hz : {300, 1000, 2500}) CHECK(std::abs(gain_db(hz)) < 0.5);
    for (double hz : {4800, 5500, 7000, 9000, 15000}) CHECK(gain_db(hz) < -40);
}

TEST_CASE("ADPCM keeps speech-like sound and every block stands alone") {
    AdpcmEncoder encoder;
    double error = 0, power = 0;
    auto samples = tone(700, 8000, 8000, 8000);
    for (size_t block = 0; block < 50; block++) {
        std::span<const int16_t, AUDIO_SAMPLES> in(&samples[block * AUDIO_SAMPLES], AUDIO_SAMPLES);
        Audio audio;
        encoder.encode(in, audio);
        CHECK(audio.sequence == block);
        std::array<int16_t, AUDIO_SAMPLES> out;
        decode_adpcm(audio, out);  // with nothing from the block before
        if (block == 0) continue;
        for (size_t i = 0; i < out.size(); i++) {
            error += std::pow(out[i] - in[i], 2);
            power += std::pow(in[i], 2);
        }
    }
    CHECK(10 * std::log10(power / error) > 25);
}

TEST_CASE("a bad step index from the link cannot read outside the table") {
    Audio audio;
    audio.step_index = 255;
    std::array<int16_t, AUDIO_SAMPLES> out;
    decode_adpcm(audio, out);
}
