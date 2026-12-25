#include "audio.h"

#include "hardware/adc.h"
#include "hardware/clocks.h"
#include "hardware/dma.h"
#include "hardware/pio.h"
#include "hardware/pwm.h"
#include "pico/stdlib.h"
#include "tusb.h"

#include "i2s.pio.h"
#include "pins.h"

#define RATE 48000
#define FRAMES 512  // in each ring, 10.7 ms
#define ADC_PER_FRAME 4
#define PWM_PER_FRAME 2
#define PWM_TOP 999  // 96 MHz / 1000 = 96 kHz

static uint32_t tower_ring[FRAMES * 2] __attribute__((aligned(4096)));
static uint16_t ear_ring[FRAMES * ADC_PER_FRAME] __attribute__((aligned(4096)));
static uint32_t mic_ring[FRAMES * PWM_PER_FRAME] __attribute__((aligned(4096)));
static int tower_dma, ear_dma, mic_dma;

static uint32_t read_at, mic_at;  // frame positions in the rings
static int32_t ear_average;       // the ADC's resting level, times 65536
static bool tower_muted;
static audio_sync_t sync;

// Keep a DMA channel going round its ring for ever. A second channel restarts it each lap.
static int start_ring(volatile void *to, const volatile void *from, bool writes_ring,
                      enum dma_channel_transfer_size size, uint count, uint dreq) {
    static uint32_t counts[3];
    static uint next;
    int data = dma_claim_unused_channel(true), restart = dma_claim_unused_channel(true);
    counts[next] = count;

    dma_channel_config c = dma_channel_get_default_config(data);
    channel_config_set_transfer_data_size(&c, size);
    channel_config_set_read_increment(&c, !writes_ring);
    channel_config_set_write_increment(&c, writes_ring);
    channel_config_set_ring(&c, writes_ring, 12);  // 4096 bytes
    channel_config_set_dreq(&c, dreq);
    channel_config_set_chain_to(&c, restart);
    dma_channel_configure(data, &c, to, from, count, false);

    dma_channel_config r = dma_channel_get_default_config(restart);
    channel_config_set_read_increment(&r, false);
    dma_channel_configure(restart, &r, &dma_hw->ch[data].al1_transfer_count_trig, &counts[next],
                          1, false);
    next++;
    return data;
}

void audio_init(void) {
    // Tower: I2S from the receiver chip. 96 MHz / 15.625 is exactly two steps per bit.
    uint offset = pio_add_program(pio0, &i2s_rx_program);
    pio_sm_config c = i2s_rx_program_get_default_config(offset);
    sm_config_set_in_pins(&c, PIN_I2S_DIN);
    sm_config_set_sideset_pins(&c, PIN_I2S_BCLK);
    sm_config_set_in_shift(&c, false, true, 32);
    sm_config_set_fifo_join(&c, PIO_FIFO_JOIN_RX);
    sm_config_set_clkdiv(&c, (float)clock_get_hz(clk_sys) / (RATE * 64 * 2));
    pio_gpio_init(pio0, PIN_I2S_BCLK);
    pio_gpio_init(pio0, PIN_I2S_FS);
    pio_gpio_init(pio0, PIN_I2S_DIN);
    gpio_set_slew_rate(PIN_I2S_BCLK, GPIO_SLEW_RATE_SLOW);
    gpio_set_slew_rate(PIN_I2S_FS, GPIO_SLEW_RATE_SLOW);
    pio_sm_set_consecutive_pindirs(pio0, 0, PIN_I2S_BCLK, 2, true);
    pio_sm_set_consecutive_pindirs(pio0, 0, PIN_I2S_DIN, 1, false);
    pio_sm_init(pio0, 0, offset, &c);
    tower_dma = start_ring(tower_ring, &pio0->rxf[0], true, DMA_SIZE_32, FRAMES * 2,
                           pio_get_dreq(pio0, 0, false));

    // Handheld audio in: four ADC samples per frame, from the 48 MHz USB clock.
    adc_init();
    adc_gpio_init(PIN_EAR_ADC);
    adc_select_input(PIN_EAR_ADC - 26);
    adc_fifo_setup(true, true, 1, false, false);
    adc_set_clkdiv(48000000 / (RATE * ADC_PER_FRAME) - 1);
    ear_dma = start_ring(ear_ring, &adc_hw->fifo, true, DMA_SIZE_16, FRAMES * ADC_PER_FRAME,
                         DREQ_ADC);
    ear_average = 2048 << 16;

    // Handheld audio out: PWM at twice the sample rate.
    uint slice = pwm_gpio_to_slice_num(PIN_MIC_PWM);
    for (uint i = 0; i < FRAMES * PWM_PER_FRAME; i++) mic_ring[i] = (PWM_TOP + 1) / 2 << 16;
    gpio_set_function(PIN_MIC_PWM, GPIO_FUNC_PWM);
    gpio_set_slew_rate(PIN_MIC_PWM, GPIO_SLEW_RATE_SLOW);
    pwm_set_wrap(slice, PWM_TOP);
    mic_dma = start_ring(&pwm_hw->slice[slice].cc, mic_ring, false, DMA_SIZE_32,
                         FRAMES * PWM_PER_FRAME, pwm_get_dreq(slice));

    dma_start_channel_mask(1u << tower_dma | 1u << ear_dma | 1u << mic_dma);
    pwm_set_enabled(slice, true);
    adc_run(true);
    pio_sm_set_enabled(pio0, 0, true);
}

static uint32_t ring_frame(int dma, bool writes, const void *ring, uint frame_bytes) {
    uintptr_t at = writes ? dma_hw->ch[dma].write_addr : dma_hw->ch[dma].read_addr;
    return (at - (uintptr_t)ring) / frame_bytes % FRAMES;
}

static int16_t clip(int32_t v) { return v > 32767 ? 32767 : v < -32768 ? -32768 : (int16_t)v; }

static int16_t ear_sample(uint32_t frame) {
    uint32_t sum = 0;
    for (int i = 0; i < ADC_PER_FRAME; i++) sum += ear_ring[frame * ADC_PER_FRAME + i] & 0xFFF;
    int32_t level = (int32_t)(sum << 14);  // 12 bits, times 65536
    ear_average += (level - ear_average) >> 12;
    return clip((level - ear_average) >> 12);
}

// Audio from the computer to the handheld. The computer's clock and ours differ slightly, so
// skip or repeat one frame when the buffer drifts.
static void fill_mic(void) {
    uint32_t playing = ring_frame(mic_dma, false, mic_ring, 4 * PWM_PER_FRAME);
    uint32_t ahead = (mic_at - playing) % FRAMES;
    if (ahead > FRAMES / 2) mic_at = (playing + 96) % FRAMES, ahead = 96;  // fell behind
    static bool running;
    uint32_t waiting = tud_audio_available() / 2;
    if (waiting >= 96) running = true;
    if (waiting > 192) {
        int16_t skip;
        tud_audio_read(&skip, 2);
    }
    for (; ahead < 144; ahead++, mic_at = (mic_at + 1) % FRAMES) {
        int16_t sample = 0;
        if (running && tud_audio_read(&sample, 2) != 2) running = false, sample = 0;
        uint32_t level = (uint32_t)((sample + 32768) * (PWM_TOP + 1) >> 16);
        for (int i = 0; i < PWM_PER_FRAME; i++)
            mic_ring[mic_at * PWM_PER_FRAME + i] = level << 16;  // channel B only
    }
}

void audio_task(void) {
    uint32_t tower = (ring_frame(tower_dma, true, tower_ring, 8) - read_at) % FRAMES;
    uint32_t ear = (ring_frame(ear_dma, true, ear_ring, 2 * ADC_PER_FRAME) - read_at) % FRAMES;
    uint32_t ready = tower < ear ? tower : ear;
    if (ready > FRAMES / 2) ready = tower > ear ? ear : 0;  // one ring is a moment behind
    if (ready) {
        uint64_t now = time_us_64();
        static int16_t block[FRAMES * 2];
        for (uint32_t i = 0; i < ready; i++, read_at = (read_at + 1) % FRAMES) {
            int16_t sample = (int16_t)(tower_ring[read_at * 2] >> 15);
            block[i * 2] = tower_muted ? 0 : sample;
            block[i * 2 + 1] = ear_sample(read_at);
        }
        if (sync.streaming) {
            uint32_t sent = tud_audio_write(block, (uint16_t)(ready * 4)) / 4;
            sync.frames += sent;
            sync.dropped += ready - sent;
            sync.time_us = now;
        }
    }
    fill_mic();
}

void audio_mute_tower(bool on) { tower_muted = on; }

audio_sync_t audio_sync(void) { return sync; }

void audio_stream_opened(bool on) { sync = (audio_sync_t){.streaming = on}; }
