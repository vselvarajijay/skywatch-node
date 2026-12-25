#include "bluetooth.h"

#include <cstring>

#include "esp_mac.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "host/ble_gap.h"
#include "host/ble_gatt.h"
#include "host/ble_hs.h"
#include "nimble/nimble_port.h"
#include "nimble/nimble_port_freertos.h"
#include "os/os_mbuf.h"
#include "services/gap/ble_svc_gap.h"
#include "services/gatt/ble_svc_gatt.h"

using namespace skywatch;

namespace bluetooth {

namespace {

// 5B1Cxxxx-7A0E-4C5B-9E0D-3F6B2A9D4E10, least significant byte first.
#define UUID(n) BLE_UUID128_INIT(0x10, 0x4E, 0x9D, 0x2A, 0x6B, 0x3F, 0x0D, 0x9E, 0x5B, 0x4C, 0x0E, 0x7A, n, 0x00, 0x1C, 0x5B)
const ble_uuid128_t SERVICE = UUID(1), EVENTS = UUID(2), COMMANDS = UUID(3);

constexpr size_t LONGEST_COMMAND = 2 + 1 + 16 * 4;

// From the Bluetooth task to the main task.
struct Event {
    enum Kind : uint8_t { CONNECTED, DISCONNECTED, READY, COMMAND } kind;
    uint16_t connection;
    uint8_t size = 0;
    uint8_t data[LONGEST_COMMAND];
};
QueueHandle_t events;

struct Client {
    bool used = false, ready = false;  // ready once it asked for notifications
    uint16_t connection = 0;
    size_t size = 0;  // of the packet that waits
    uint8_t packet[244];
};
Client clients[CLIENTS];
uint16_t events_handle;
char name[] = "Skywatch 0000";

void advertise();

void post(Event::Kind kind, uint16_t connection) {
    Event event{.kind = kind, .connection = connection, .data = {}};
    xQueueSend(events, &event, portMAX_DELAY);
}

int on_command(uint16_t connection, uint16_t, ble_gatt_access_ctxt *access, void *) {
    Event event{.kind = Event::COMMAND, .connection = connection, .data = {}};
    uint16_t size = 0;
    if (ble_hs_mbuf_to_flat(access->om, event.data, sizeof event.data, &size))
        return BLE_ATT_ERR_INVALID_ATTR_VALUE_LEN;
    event.size = uint8_t(size);
    return xQueueSend(events, &event, 0) ? 0 : BLE_ATT_ERR_INSUFFICIENT_RES;
}

#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wmissing-field-initializers"  // the rest is meant to be 0
const ble_gatt_chr_def CHARACTERISTICS[] = {
    {.uuid = &EVENTS.u,
     .access_cb = [](uint16_t, uint16_t, ble_gatt_access_ctxt *, void *) { return 0; },
     .flags = BLE_GATT_CHR_F_NOTIFY,
     .val_handle = &events_handle},
    {.uuid = &COMMANDS.u,
     .access_cb = on_command,
     .flags = BLE_GATT_CHR_F_WRITE | BLE_GATT_CHR_F_WRITE_NO_RSP},
    {},
};
const ble_gatt_svc_def SERVICES[] = {
    {.type = BLE_GATT_SVC_TYPE_PRIMARY, .uuid = &SERVICE.u, .characteristics = CHARACTERISTICS},
    {},
};
#pragma GCC diagnostic pop

int on_gap(ble_gap_event *event, void *) {
    switch (event->type) {
    case BLE_GAP_EVENT_CONNECT:
        if (event->connect.status == 0) {
            uint16_t connection = event->connect.conn_handle;
            // Ask for long packets, the fast radio mode and a 15 to 30 ms interval. The phone
            // decides.
            ble_gap_set_data_len(connection, 251, 2120);
            ble_gap_set_prefered_le_phy(connection, BLE_GAP_LE_PHY_2M_MASK, BLE_GAP_LE_PHY_2M_MASK, 0);
            ble_gap_upd_params wanted = {};
            wanted.itvl_min = 12, wanted.itvl_max = 24;
            wanted.supervision_timeout = 500;
            ble_gap_update_params(connection, &wanted);
            post(Event::CONNECTED, connection);
        }
        advertise();
        break;
    case BLE_GAP_EVENT_DISCONNECT:
        post(Event::DISCONNECTED, event->disconnect.conn.conn_handle);
        advertise();
        break;
    case BLE_GAP_EVENT_SUBSCRIBE:
        if (event->subscribe.attr_handle == events_handle && event->subscribe.cur_notify)
            post(Event::READY, event->subscribe.conn_handle);
        break;
    }
    return 0;
}

// Fails when all connections are in use. The next disconnection starts it again.
void advertise() {
    ble_hs_adv_fields fields = {};
    fields.flags = BLE_HS_ADV_F_DISC_GEN | BLE_HS_ADV_F_BREDR_UNSUP;
    fields.uuids128 = &SERVICE;
    fields.num_uuids128 = 1;
    fields.uuids128_is_complete = 1;
    ble_gap_adv_set_fields(&fields);
    ble_hs_adv_fields more = {};
    more.name = reinterpret_cast<uint8_t *>(name);
    more.name_len = uint8_t(strlen(name));
    more.name_is_complete = 1;
    ble_gap_adv_rsp_set_fields(&more);
    ble_gap_adv_params params = {};
    params.conn_mode = BLE_GAP_CONN_MODE_UND;
    params.disc_mode = BLE_GAP_DISC_MODE_GEN;
    params.itvl_min = 160, params.itvl_max = 240;  // 100 to 150 ms
    ble_gap_adv_start(BLE_OWN_ADDR_PUBLIC, nullptr, BLE_HS_FOREVER, &params, on_gap, nullptr);
}

Client *find(uint16_t connection) {
    for (Client &c : clients)
        if (c.used && c.connection == connection) return &c;
    return nullptr;
}

void handle(const Event &event, Receiver &receiver) {
    Client *client = find(event.connection);
    if (event.kind == Event::CONNECTED && !client)
        for (Client &c : clients)
            if (!c.used) {
                c = {};
                c.used = true;
                c.connection = event.connection;
                receiver.outbox(1 + size_t(&c - clients)).reset();
                break;
            }
    if (!client) return;
    size_t number = 1 + size_t(client - clients);
    if (event.kind == Event::READY) client->ready = true;
    if (event.kind == Event::COMMAND)
        receiver.on_command(number, Bytes(event.data, event.size));
    if (event.kind == Event::DISCONNECTED) {
        client->used = false;
        receiver.outbox(number).reset();
    }
}

void send(Client &client, Outbox &outbox) {
    // Leave some buffers for the Bluetooth stack itself.
    while (client.ready && os_msys_num_free() > 12) {
        if (client.size == 0) {
            size_t mtu = ble_att_mtu(client.connection);
            size_t most = mtu > 3 ? std::min(mtu - 3, sizeof client.packet) : 0;
            client.size = outbox.pull(std::span(client.packet).first(most));
            if (client.size == 0) return;
        }
        os_mbuf *packet = ble_hs_mbuf_from_flat(client.packet, uint16_t(client.size));
        if (!packet) return;
        int error = ble_gatts_notify_custom(client.connection, events_handle, packet);
        if (error == BLE_HS_ENOMEM) return;  // try the same packet again
        client.size = 0;
    }
}

}  // namespace

void start() {
    events = xQueueCreate(16, sizeof(Event));
    ESP_ERROR_CHECK(nimble_port_init());
    uint8_t mac[6];
    ESP_ERROR_CHECK(esp_read_mac(mac, ESP_MAC_BT));
    snprintf(name, sizeof name, "Skywatch %02X%02X", mac[4], mac[5]);
    ble_svc_gap_init();
    ble_svc_gatt_init();
    ESP_ERROR_CHECK(ble_gatts_count_cfg(SERVICES));
    ESP_ERROR_CHECK(ble_gatts_add_svcs(SERVICES));
    ble_svc_gap_device_name_set(name);
    ble_hs_cfg.sync_cb = advertise;
    nimble_port_freertos_init([](void *) {
        nimble_port_run();
        nimble_port_freertos_deinit();
    });
}

void run(Receiver &receiver) {
    Event event;
    while (xQueueReceive(events, &event, 0)) handle(event, receiver);
    for (size_t i = 0; i < CLIENTS; i++)
        if (clients[i].used) send(clients[i], receiver.outbox(1 + i));
}

bool connected() {
    return std::any_of(std::begin(clients), std::end(clients), [](auto &c) { return c.used; });
}

}  // namespace bluetooth
