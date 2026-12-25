// What the board tells the computer it is: a USB Audio Class 2 sound card and two serial ports.
// Linux has drivers for both. IDs 1209:0001 are pid.codes' shared test IDs. A board that is
// sold or given away needs its own.

#include "pico/unique_id.h"
#include "tusb.h"

#include "audio.h"

enum { ITF_AUDIO, ITF_PLAY, ITF_RECORD, ITF_CONTROL, ITF_CONTROL_DATA, ITF_ADSB, ITF_ADSB_DATA, ITF_COUNT };
enum { EP_AUDIO = 0x01, EP_CONTROL_NOTE = 0x82, EP_CONTROL = 0x03, EP_ADSB_NOTE = 0x84, EP_ADSB = 0x05 };
enum { STR_LANGUAGE, STR_MAKER, STR_PRODUCT, STR_SERIAL, STR_CONTROL, STR_ADSB };
enum { CLOCK = 1, PLAY_IN, PLAY_OUT, RECORD_IN, RECORD_OUT };

static const tusb_desc_device_t device = {
    .bLength = sizeof(tusb_desc_device_t),
    .bDescriptorType = TUSB_DESC_DEVICE,
    .bcdUSB = 0x0200,
    .bDeviceClass = TUSB_CLASS_MISC,
    .bDeviceSubClass = MISC_SUBCLASS_COMMON,
    .bDeviceProtocol = MISC_PROTOCOL_IAD,
    .bMaxPacketSize0 = CFG_TUD_ENDPOINT0_SIZE,
    .idVendor = 0x1209,
    .idProduct = 0x0001,
    .bcdDevice = 0x0001,
    .iManufacturer = STR_MAKER,
    .iProduct = STR_PRODUCT,
    .iSerialNumber = STR_SERIAL,
    .bNumConfigurations = 1,
};

#define CONFIG_LEN (TUD_CONFIG_DESC_LEN + RADIO_AUDIO_DESC_LEN + 2 * TUD_CDC_DESC_LEN)
#define ISO(sync) \
    (uint8_t)((uint8_t)TUSB_XFER_ISOCHRONOUS | (uint8_t)(sync) | (uint8_t)TUSB_ISO_EP_ATT_DATA)

// clang-format off
#define STREAM(itf, terminal, channels, ep, sync, size) \
    TUD_AUDIO_DESC_STD_AS_INT(itf, 0, 0, 0), \
    TUD_AUDIO_DESC_STD_AS_INT(itf, 1, 1, 0), \
    TUD_AUDIO_DESC_CS_AS_INT(terminal, AUDIO_CTRL_NONE, AUDIO_FORMAT_TYPE_I, \
        AUDIO_DATA_FORMAT_TYPE_I_PCM, channels, AUDIO_CHANNEL_CONFIG_NON_PREDEFINED, 0), \
    TUD_AUDIO_DESC_TYPE_I_FORMAT(2, 16), \
    TUD_AUDIO_DESC_STD_AS_ISO_EP(ep, ISO(sync), size, 1), \
    TUD_AUDIO_DESC_CS_AS_ISO_EP(AUDIO_CS_AS_ISO_DATA_EP_ATT_NON_MAX_PACKETS_OK, AUDIO_CTRL_NONE, \
        AUDIO_CS_AS_ISO_DATA_EP_LOCK_DELAY_UNIT_UNDEFINED, 0)

static const uint8_t configuration[] = {
    TUD_CONFIG_DESCRIPTOR(1, ITF_COUNT, 0, CONFIG_LEN, 0, 500),

    TUD_AUDIO_DESC_IAD(ITF_AUDIO, 3, 0),
    TUD_AUDIO_DESC_STD_AC(ITF_AUDIO, 0, STR_PRODUCT),
    TUD_AUDIO_DESC_CS_AC(0x0200, AUDIO_FUNC_OTHER, RADIO_AUDIO_CONTROL_LEN,
        AUDIO_CS_AS_INTERFACE_CTRL_LATENCY_POS),
    TUD_AUDIO_DESC_CLK_SRC(CLOCK, AUDIO_CLOCK_SOURCE_ATT_INT_FIX_CLK,
        AUDIO_CTRL_R << AUDIO_CLOCK_SOURCE_CTRL_CLK_FRQ_POS, 0, 0),
    TUD_AUDIO_DESC_INPUT_TERM(PLAY_IN, AUDIO_TERM_TYPE_USB_STREAMING, 0, CLOCK, 1,
        AUDIO_CHANNEL_CONFIG_NON_PREDEFINED, 0, 0, 0),
    TUD_AUDIO_DESC_OUTPUT_TERM(PLAY_OUT, AUDIO_TERM_TYPE_OUT_DESKTOP_SPEAKER, 0, PLAY_IN, CLOCK, 0, 0),
    TUD_AUDIO_DESC_INPUT_TERM(RECORD_IN, AUDIO_TERM_TYPE_IN_GENERIC_MIC, 0, CLOCK, 2,
        AUDIO_CHANNEL_CONFIG_NON_PREDEFINED, 0, 0, 0),
    TUD_AUDIO_DESC_OUTPUT_TERM(RECORD_OUT, AUDIO_TERM_TYPE_USB_STREAMING, 0, RECORD_IN, CLOCK, 0, 0),
    STREAM(ITF_PLAY, PLAY_IN, 1, EP_AUDIO, TUSB_ISO_EP_ATT_ADAPTIVE,
        CFG_TUD_AUDIO_FUNC_1_EP_OUT_SZ_MAX),
    STREAM(ITF_RECORD, RECORD_OUT, 2, EP_AUDIO | 0x80, TUSB_ISO_EP_ATT_ASYNCHRONOUS,
        CFG_TUD_AUDIO_FUNC_1_EP_IN_SZ_MAX),

    TUD_CDC_DESCRIPTOR(ITF_CONTROL, STR_CONTROL, EP_CONTROL_NOTE, 8, EP_CONTROL, EP_CONTROL | 0x80, 64),
    TUD_CDC_DESCRIPTOR(ITF_ADSB, STR_ADSB, EP_ADSB_NOTE, 8, EP_ADSB, EP_ADSB | 0x80, 64),
};
// clang-format on
_Static_assert(sizeof configuration == CONFIG_LEN, "descriptor length");

const uint8_t *tud_descriptor_device_cb(void) { return (const uint8_t *)&device; }

const uint8_t *tud_descriptor_configuration_cb(uint8_t index) {
    (void)index;
    return configuration;
}

const uint16_t *tud_descriptor_string_cb(uint8_t index, uint16_t language) {
    (void)language;
    static const char *const strings[] = {
        [STR_MAKER] = "Skywatch", [STR_PRODUCT] = "Skywatch Radio",
        [STR_CONTROL] = "Radio control", [STR_ADSB] = "ADS-B data"};
    static uint16_t answer[33];
    char serial[2 * PICO_UNIQUE_BOARD_ID_SIZE_BYTES + 1];
    size_t count = 0;
    if (index == STR_LANGUAGE) {
        answer[++count] = 0x0409;
    } else {
        const char *text = index < TU_ARRAY_SIZE(strings) ? strings[index] : NULL;
        if (index == STR_SERIAL) {
            pico_get_unique_board_id_string(serial, sizeof serial);
            text = serial;
        }
        if (!text) return NULL;
        while (text[count] && count < 32) answer[count + 1] = (uint8_t)text[count], count++;
    }
    answer[0] = (uint16_t)(TUSB_DESC_STRING << 8 | (2 * count + 2));
    return answer;
}

// The only thing the computer may ask of the sound card is its fixed sample rate.
bool tud_audio_get_req_entity_cb(uint8_t rhport, const tusb_control_request_t *request) {
    if (TU_U16_HIGH(request->wIndex) != CLOCK) return false;
    uint8_t control = TU_U16_HIGH(request->wValue);
    if (control == AUDIO_CS_CTRL_SAM_FREQ && request->bRequest == AUDIO_CS_REQ_CUR) {
        audio_control_cur_4_t rate = {.bCur = AUDIO_RATE};
        return tud_audio_buffer_and_schedule_control_xfer(rhport, request, &rate, sizeof rate);
    }
    if (control == AUDIO_CS_CTRL_SAM_FREQ && request->bRequest == AUDIO_CS_REQ_RANGE) {
        audio_control_range_4_n_t(1) range = {
            .wNumSubRanges = 1, .subrange = {{.bMin = AUDIO_RATE, .bMax = AUDIO_RATE, .bRes = 0}}};
        return tud_audio_buffer_and_schedule_control_xfer(rhport, request, &range, sizeof range);
    }
    if (control == AUDIO_CS_CTRL_CLK_VALID && request->bRequest == AUDIO_CS_REQ_CUR) {
        audio_control_cur_1_t valid = {.bCur = 1};
        return tud_audio_buffer_and_schedule_control_xfer(rhport, request, &valid, sizeof valid);
    }
    return false;
}

bool tud_audio_set_req_entity_cb(uint8_t rhport, const tusb_control_request_t *request, uint8_t *data) {
    (void)rhport, (void)data;
    // Some systems set the rate even though there is only one.
    return TU_U16_HIGH(request->wIndex) == CLOCK &&
           TU_U16_HIGH(request->wValue) == AUDIO_CS_CTRL_SAM_FREQ;
}

bool tud_audio_set_itf_cb(uint8_t rhport, const tusb_control_request_t *request) {
    (void)rhport;
    if (tu_u16_low(request->wIndex) == ITF_RECORD)
        audio_stream_opened(tu_u16_low(request->wValue) == 1);
    return true;
}

bool tud_audio_set_itf_close_EP_cb(uint8_t rhport, const tusb_control_request_t *request) {
    (void)rhport;
    if (tu_u16_low(request->wIndex) == ITF_RECORD) audio_stream_opened(false);
    return true;
}
