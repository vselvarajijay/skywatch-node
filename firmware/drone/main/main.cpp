// The drone chip, an ESP32-C5. Listens for Remote ID on Wi-Fi and Bluetooth and passes what it
// hears to the main chip. It never transmits: no connection, no probe, no scan request.
#include <atomic>
#include <cstring>

#include "driver/uart.h"
#include "soc/uart_pins.h"
#include "esp_task_wdt.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "host/ble_gap.h"
#include "host/ble_hs.h"
#include "nimble/nimble_port.h"
#include "nimble/nimble_port_freertos.h"
#include "nvs_flash.h"

#include "framing.h"
#include "protocol.h"
#include "remote_id.h"

using namespace skywatch;

namespace {

constexpr uart_port_t PORT = UART_NUM_0;  // to the main chip
constexpr int BAUD = 921600;

constexpr size_t LARGEST_PACK = 3 + 9 * REMOTE_ID_MESSAGE;

struct Heard {
    uint8_t transmitter[6];
    Link link;
    int8_t signal_dbm;
    uint8_t size;
    uint8_t messages[LARGEST_PACK];
};

QueueHandle_t heard_queue;
std::atomic<bool> bluetooth_ok = false;

void pass_on(const uint8_t *transmitter, Link link, int signal_dbm, Bytes messages) {
    if (messages.empty() || messages.size() > LARGEST_PACK) return;
    Heard heard;
    memcpy(heard.transmitter, transmitter, 6);
    heard.link = link;
    heard.signal_dbm = int8_t(signal_dbm);
    heard.size = uint8_t(messages.size());
    memcpy(heard.messages, messages.data(), messages.size());
    xQueueSend(heard_queue, &heard, 0);  // when it is full, the next broadcast will do
}

// --- Wi-Fi -------------------------------------------------------------------

// Channel 6 every second time, as most drones use it. 44 and 149 are the 5 GHz channels of
// neighbour awareness networking. A drone sends at least once a second.
constexpr uint8_t CHANNELS[] = {6, 149, 6, 44, 6, 1, 6, 11};
constexpr uint32_t DWELL_MS = 220;  // estimate, to be set on hardware

void on_wifi_frame(void *buffer, wifi_promiscuous_pkt_type_t type) {
    if (type != WIFI_PKT_MGMT) return;
    auto *packet = static_cast<const wifi_promiscuous_pkt_t *>(buffer);
    size_t size = packet->rx_ctrl.sig_len;
    if (size < 24 + 4) return;
    Bytes frame(packet->payload, size - 4);  // without the frame's checksum
    Link link;
    Bytes messages = remote_id_in_wifi(frame, link);
    pass_on(packet->payload + 10, link, packet->rx_ctrl.rssi, messages);
}

void start_wifi() {
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    wifi_init_config_t config = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&config));
    ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_NULL));
    ESP_ERROR_CHECK(esp_wifi_start());
    ESP_ERROR_CHECK(esp_wifi_set_band_mode(WIFI_BAND_MODE_AUTO));
    wifi_promiscuous_filter_t filter = {.filter_mask = WIFI_PROMIS_FILTER_MASK_MGMT};
    ESP_ERROR_CHECK(esp_wifi_set_promiscuous_filter(&filter));
    ESP_ERROR_CHECK(esp_wifi_set_promiscuous_rx_cb(on_wifi_frame));
    ESP_ERROR_CHECK(esp_wifi_set_promiscuous(true));
}

// --- Bluetooth ---------------------------------------------------------------

// A long advertisement arrives in parts.
struct {
    ble_addr_t from;
    uint8_t set = 0;
    size_t size = 0;
    uint8_t data[LARGEST_PACK + 6 + 32];
} parts;

int on_bluetooth(ble_gap_event *event, void *) {
    if (event->type != BLE_GAP_EVENT_EXT_DISC) return 0;
    const ble_gap_ext_disc_desc &d = event->ext_disc;
    Link link = d.props & BLE_HCI_ADV_LEGACY_MASK ? Link::BLUETOOTH_4 : Link::BLUETOOTH_5;
    Bytes data(d.data, d.length_data);
    bool same = parts.size > 0 && parts.set == d.sid && ble_addr_cmp(&parts.from, &d.addr) == 0;
    if (same || d.data_status == BLE_GAP_EXT_ADV_DATA_STATUS_INCOMPLETE) {
        if (!same) parts.size = 0;
        if (parts.size + data.size() > sizeof parts.data) {
            parts.size = 0;
            return 0;
        }
        parts.from = d.addr;
        parts.set = d.sid;
        memcpy(parts.data + parts.size, data.data(), data.size());
        parts.size += data.size();
        if (d.data_status == BLE_GAP_EXT_ADV_DATA_STATUS_INCOMPLETE) return 0;
        data = Bytes(parts.data, parts.size);
        parts.size = 0;
    }
    pass_on(d.addr.val, link, d.rssi, remote_id_in_bluetooth(data));
    return 0;
}

void scan_bluetooth() {
    // Half of the time, as Wi-Fi shares the antenna. Passive: only listen. Units of 0.625 ms.
    ble_gap_ext_disc_params listen = {};
    listen.itvl = 160, listen.window = 80, listen.passive = 1;
    int error = ble_gap_ext_disc(BLE_OWN_ADDR_PUBLIC, 0, 0, 0, BLE_HCI_SCAN_FILT_NO_WL, 0, &listen,
                                 &listen, on_bluetooth, nullptr);
    bluetooth_ok = error == 0;
}

void start_bluetooth() {
    ESP_ERROR_CHECK(nimble_port_init());
    ble_hs_cfg.sync_cb = scan_bluetooth;
    ble_hs_cfg.reset_cb = [](int) { bluetooth_ok = false; };
    nimble_port_freertos_init([](void *) {
        nimble_port_run();
        nimble_port_freertos_deinit();
    });
}

// -----------------------------------------------------------------------------

void send(Bytes message) {
    std::array<uint8_t, MAX_FRAME> frame;
    Bytes framed = encode_frame(message, frame);
    uart_write_bytes(PORT, framed.data(), framed.size());
}

}  // namespace

extern "C" void app_main() {
    esp_err_t error = nvs_flash_init();
    if (error == ESP_ERR_NVS_NO_FREE_PAGES || error == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ESP_ERROR_CHECK(nvs_flash_init());
    }
    uart_config_t uart = {};
    uart.baud_rate = BAUD;
    uart.data_bits = UART_DATA_8_BITS;
    uart.source_clk = UART_SCLK_DEFAULT;
    ESP_ERROR_CHECK(uart_driver_install(PORT, 256, 8192, 0, nullptr, 0));
    ESP_ERROR_CHECK(uart_param_config(PORT, &uart));
    ESP_ERROR_CHECK(uart_set_pin(PORT, U0TXD_GPIO_NUM, U0RXD_GPIO_NUM, -1, -1));
    const uint8_t end = 0;
    uart_write_bytes(PORT, &end, 1);  // ends whatever the ROM printed

    heard_queue = xQueueCreate(32, sizeof(Heard));
    start_wifi();
    start_bluetooth();
    ESP_ERROR_CHECK(esp_task_wdt_add(nullptr));

    MessageBuffer buffer;
    size_t channel = 0;
    bool wifi_ok = true;
    TickType_t next_channel = xTaskGetTickCount(), next_status = next_channel;
    while (true) {
        esp_task_wdt_reset();
        TickType_t now = xTaskGetTickCount();
        if (int32_t(now - next_channel) >= 0) {
            next_channel = now + pdMS_TO_TICKS(DWELL_MS);
            wifi_ok = esp_wifi_set_channel(CHANNELS[channel], WIFI_SECOND_CHAN_NONE) == ESP_OK;
            channel = (channel + 1) % std::size(CHANNELS);
        }
        if (int32_t(now - next_status) >= 0) {
            next_status = now + pdMS_TO_TICKS(1000);
            send(encode(DroneChipStatus{.radios_ok = wifi_ok && bluetooth_ok}, buffer));
        }
        Heard heard;
        if (!xQueueReceive(heard_queue, &heard, pdMS_TO_TICKS(20))) continue;
        DroneFrame frame{.link = heard.link,
                         .signal_dbm = heard.signal_dbm,
                         .messages = Bytes(heard.messages, heard.size)};
        memcpy(frame.transmitter.data(), heard.transmitter, 6);
        send(encode(frame, buffer));
    }
}
