#include "remote_id.h"

namespace skywatch {

namespace {

constexpr uint8_t BASIC_ID = 0, LOCATION = 1, SYSTEM = 4, PACK = 0xF;
constexpr size_t MAX_IN_PACK = 9;

bool starts_with(Bytes data, std::initializer_list<uint8_t> start) {
    return data.size() >= start.size() && std::equal(start.begin(), start.end(), data.begin());
}

// The length of the message or pack at the start of `data`, or 0 if it is not a whole one.
size_t whole(Bytes data) {
    if (data.size() < REMOTE_ID_MESSAGE) return 0;
    if (data[0] >> 4 != PACK) return REMOTE_ID_MESSAGE;
    size_t count = data[2], length = 3 + count * REMOTE_ID_MESSAGE;
    bool good = data[1] == REMOTE_ID_MESSAGE && count >= 1 && count <= MAX_IN_PACK;
    return good && data.size() >= length ? length : 0;
}

Bytes trimmed(Bytes data) { return data.first(whole(data)); }

void set(Drone &drone, uint16_t known, bool valid) {
    drone.known = valid ? drone.known | known : drone.known & ~known;
}

bool good_position(int32_t latitude, int32_t longitude) {
    bool in_range = latitude >= -900000000 && latitude <= 900000000 && longitude >= -1800000000 &&
                    longitude <= 1800000000;
    return in_range && (latitude != 0 || longitude != 0);  // 0, 0 means unknown
}

// Half metres above -1000 m, and 0 when unknown.
int32_t altitude_dm(uint16_t encoded) { return encoded * 5 - 10000; }

void read_basic_id(Reader &r, Drone &drone) {
    uint8_t kinds = r.u8();
    Bytes id = r.bytes(20);
    uint8_t kind = kinds >> 4;
    // A drone may send two. Keep its serial number, which is kind 1.
    if (kind == 0 || (drone.id_kind == 1 && kind != 1)) return;
    drone.id_kind = kind;
    drone.craft_kind = kinds & 0xF;
    std::copy(id.begin(), id.end(), drone.id.begin());
    set(drone, Drone::ID, true);
}

bool read_location(Reader &r, Drone &drone) {
    uint8_t bits = r.u8();
    drone.status = bits >> 4;
    uint16_t direction = uint16_t(r.u8() + (bits & 2 ? 180 : 0));
    uint16_t speed = r.u8();
    speed = uint16_t(bits & 1 ? speed * 75 + 255 * 25 : speed * 25);
    int8_t vertical = r.i8();
    int32_t latitude = r.i32(), longitude = r.i32();
    r.u16();  // pressure altitude
    uint16_t altitude = r.u16(), height = r.u16();

    set(drone, Drone::DIRECTION, direction <= 360);
    drone.direction_deg = direction % 360;
    set(drone, Drone::SPEED, speed != 25500);
    drone.speed_cms = speed;
    set(drone, Drone::VERTICAL_SPEED, vertical >= -124 && vertical <= 124);
    drone.vertical_speed_cms = int16_t(vertical * 50);
    set(drone, Drone::ALTITUDE, altitude != 0);
    drone.altitude_dm = altitude_dm(altitude);
    set(drone, Drone::HEIGHT, height != 0);
    set(drone, Drone::HEIGHT_ABOVE_GROUND, bits & 4);
    drone.height_dm = altitude_dm(height);
    bool position = good_position(latitude, longitude);
    if (position) {  // otherwise keep the last one, whose age keeps growing
        drone.latitude_e7 = latitude;
        drone.longitude_e7 = longitude;
        set(drone, Drone::POSITION, true);
    }
    return position;
}

void read_system(Reader &r, Drone &drone) {
    drone.operator_kind = r.u8() & 3;
    int32_t latitude = r.i32(), longitude = r.i32();
    r.bytes(8);  // group area and its limits, category
    uint16_t altitude = r.u16();
    set(drone, Drone::OPERATOR_POSITION, good_position(latitude, longitude));
    drone.operator_latitude_e7 = latitude;
    drone.operator_longitude_e7 = longitude;
    set(drone, Drone::OPERATOR_ALTITUDE, altitude != 0);
    drone.operator_altitude_dm = altitude_dm(altitude);
}

}  // namespace

Bytes remote_id_in_bluetooth(Bytes data) {
    while (data.size() >= 2 && data[0] >= 1 && data.size() > data[0]) {
        Bytes field = data.subspan(1, data[0]);
        // Service data, ASTM's service 0xFFFA, application Remote ID, then a counter.
        if (starts_with(field, {0x16, 0xFA, 0xFF, 0x0D}) && field.size() > 5)
            return trimmed(field.subspan(5));
        data = data.subspan(1 + data[0]);
    }
    return {};
}

Bytes remote_id_in_wifi(Bytes frame, Link &link) {
    constexpr size_t HEADER = 24;
    if (frame.size() < HEADER) return {};
    if (frame[0] == 0x80) {  // beacon
        link = Link::WIFI_BEACON;
        if (frame.size() < HEADER + 12) return {};
        Bytes data = frame.subspan(HEADER + 12);
        while (data.size() >= 2 && data.size() >= size_t(2) + data[1]) {
            Bytes field = data.subspan(2, data[1]);
            if (data[0] == 221 && starts_with(field, {0xFA, 0x0B, 0xBC, 0x0D}) && field.size() > 5)
                return trimmed(field.subspan(5));
            data = data.subspan(2 + data[1]);
        }
    } else if (frame[0] == 0xD0) {  // action frame: neighbour awareness networking
        link = Link::WIFI_NAN;
        Bytes data = frame.subspan(HEADER);
        if (!starts_with(data, {0x04, 0x09, 0x50, 0x6F, 0x9A, 0x13})) return {};
        data = data.subspan(6);
        while (data.size() >= 3) {
            size_t length = data[1] | data[2] << 8;
            if (data.size() < 3 + length) return {};
            Bytes field = data.subspan(3, length);
            // Service "org.opendroneid.remoteid", three bytes, a length, a counter.
            if (data[0] == 3 && starts_with(field, {0x88, 0x69, 0x19, 0x9D, 0x92, 0x09}) &&
                field.size() > 11)
                return trimmed(field.subspan(11));
            data = data.subspan(3 + length);
        }
    }
    return {};
}

DroneUpdate read_remote_id(Bytes data, Drone &drone) {
    DroneUpdate update;
    data = trimmed(data);
    if (data.empty()) return update;
    if (data[0] >> 4 == PACK) data = data.subspan(3);
    for (; data.size() >= REMOTE_ID_MESSAGE; data = data.subspan(REMOTE_ID_MESSAGE)) {
        Reader r(data.first(REMOTE_ID_MESSAGE));
        uint8_t type = r.u8() >> 4;
        if (type == PACK) return update;  // a pack inside a pack is not allowed
        update.any = true;
        if (type == BASIC_ID) read_basic_id(r, drone);
        if (type == LOCATION) update.position |= read_location(r, drone);
        if (type == SYSTEM) read_system(r, drone);
    }
    return update;
}

}  // namespace skywatch
