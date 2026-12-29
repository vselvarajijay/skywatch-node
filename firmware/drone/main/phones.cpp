#include "phones.h"

#include <cstring>

#include "esp_mac.h"
#include "esp_random.h"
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

namespace phones {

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

struct Phone {
    bool used = false, ready = false;  // ready once it asked for notifications
    uint16_t connection = 0;
    PhoneQueue queue;
    PhoneState told;
};
Phone phones[PHONES];
uint8_t session;  // of the last connection
uint32_t told_ms;
uint16_t events_handle;
char name[] = "Skywatch 0000";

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

constexpr uint8_t ADVERTISEMENT = 0;

// Fails while it already runs, or when all connections are in use. The next disconnection starts
// it again.
void start_advertising() { ble_gap_ext_adv_start(ADVERTISEMENT, 0, 0); }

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
        start_advertising();
        break;
    case BLE_GAP_EVENT_DISCONNECT:
        post(Event::DISCONNECTED, event->disconnect.conn.conn_handle);
        start_advertising();
        break;
    case BLE_GAP_EVENT_ADV_COMPLETE:
        start_advertising();
        break;
    case BLE_GAP_EVENT_SUBSCRIBE:
        if (event->subscribe.attr_handle == events_handle && event->subscribe.cur_notify)
            post(Event::READY, event->subscribe.conn_handle);
        break;
    }
    return 0;
}

Phone *find(uint16_t connection) {
    for (Phone &p : phones)
        if (p.used && p.connection == connection) return &p;
    return nullptr;
}

void report(Phone &phone, void (*tell)(Bytes)) {
    phone.told = phone.queue.state(uint8_t(&phone - phones));
    MessageBuffer buffer;
    tell(encode(phone.told, buffer));
}

void handle(const Event &event, void (*tell)(Bytes)) {
    Phone *phone = find(event.connection);
    if (event.kind == Event::CONNECTED && !phone)
        for (Phone &p : phones)
            if (!p.used) {
                p.used = true, p.ready = false;
                p.connection = event.connection;
                if (++session == 0) session = 1;  // 0 means nobody
                p.queue.open(session);
                report(p, tell);  // before its first command
                break;
            }
    if (!phone) return;
    if (event.kind == Event::READY) phone->ready = true;
    if (event.kind == Event::COMMAND) {
        MessageBuffer buffer;
        tell(encode(PhoneCommand{.phone = uint8_t(phone - phones),
                                 .session = phone->queue.session(),
                                 .data = Bytes(event.data, event.size)},
                    buffer));
    }
    if (event.kind == Event::DISCONNECTED) {
        phone->used = false;
        phone->queue.close();
    }
}

void notify(Phone &phone) {
    if (!phone.ready) return;
    size_t mtu = ble_att_mtu(phone.connection);
    phone.queue.set_longest(mtu > 3 ? mtu - 3 : 0);
    // Leave some buffers for the Bluetooth stack itself.
    while (os_msys_num_free() > 12) {
        Bytes data = phone.queue.front();
        if (data.empty()) return;
        os_mbuf *packet = ble_hs_mbuf_from_flat(data.data(), uint16_t(data.size()));
        if (!packet) return;
        int error = ble_gatts_notify_custom(phone.connection, events_handle, packet);
        if (error == BLE_HS_ENOMEM) return;  // try the same packet again
        phone.queue.pop();
    }
}

// Legacy advertising through the extended interface, which scanning for new drones needs.
void set_up_advertising() {
    ble_gap_ext_adv_params params = {};
    params.connectable = params.scannable = params.legacy_pdu = 1;
    params.itvl_min = 160, params.itvl_max = 240;  // 100 to 150 ms
    params.own_addr_type = BLE_OWN_ADDR_PUBLIC;
    params.primary_phy = params.secondary_phy = BLE_HCI_LE_PHY_1M;
    params.tx_power = 0;  // dBm, as in sdkconfig.defaults
    ESP_ERROR_CHECK(ble_gap_ext_adv_configure(ADVERTISEMENT, &params, nullptr, on_gap, nullptr));

    ble_hs_adv_fields fields = {};
    fields.flags = BLE_HS_ADV_F_DISC_GEN | BLE_HS_ADV_F_BREDR_UNSUP;
    fields.uuids128 = &SERVICE;
    fields.num_uuids128 = 1;
    fields.uuids128_is_complete = 1;
    os_mbuf *data = os_msys_get_pkthdr(BLE_HS_ADV_MAX_SZ, 0);
    ESP_ERROR_CHECK(ble_hs_adv_set_fields_mbuf(&fields, data));
    ESP_ERROR_CHECK(ble_gap_ext_adv_set_data(ADVERTISEMENT, data));
    ble_hs_adv_fields more = {};
    more.name = reinterpret_cast<uint8_t *>(name);
    more.name_len = uint8_t(strlen(name));
    more.name_is_complete = 1;
    data = os_msys_get_pkthdr(BLE_HS_ADV_MAX_SZ, 0);
    ESP_ERROR_CHECK(ble_hs_adv_set_fields_mbuf(&more, data));
    ESP_ERROR_CHECK(ble_gap_ext_adv_rsp_set_data(ADVERTISEMENT, data));
}

}  // namespace

void start() {
    events = xQueueCreate(16, sizeof(Event));
    ESP_ERROR_CHECK(events ? ESP_OK : ESP_ERR_NO_MEM);
    session = uint8_t(esp_random());  // so that the main chip notices a restart
    uint8_t mac[6];
    ESP_ERROR_CHECK(esp_read_mac(mac, ESP_MAC_BT));
    snprintf(name, sizeof name, "Skywatch %02X%02X", mac[4], mac[5]);
    ble_svc_gap_init();
    ble_svc_gatt_init();
    ESP_ERROR_CHECK(ble_gatts_count_cfg(SERVICES));
    ESP_ERROR_CHECK(ble_gatts_add_svcs(SERVICES));
    ble_svc_gap_device_name_set(name);
}

void advertise() {
    set_up_advertising();
    start_advertising();
}

void put(const PhonePacket &packet) {
    if (packet.phone < PHONES) phones[packet.phone].queue.put(packet);
}

void run(uint32_t now_ms, void (*tell)(Bytes)) {
    Event event;
    while (xQueueReceive(events, &event, 0)) handle(event, tell);
    bool all = now_ms - told_ms >= PHONE_REPORT_MS;
    if (all) told_ms = now_ms;
    for (Phone &phone : phones) {
        if (phone.used) notify(phone);
        if (all || phone.queue.state(phone.told.phone) != phone.told) report(phone, tell);
    }
}

}  // namespace phones
