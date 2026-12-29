#include "protocol.h"

namespace skywatch {

namespace {

// Writes the type, then the payload, then its length.
template <typename Fill>
Bytes message(Type type, MessageBuffer &buffer, Fill fill) {
    Writer writer(std::span<uint8_t>(buffer).subspan(2));
    fill(writer);
    if (!writer.ok()) return {};
    buffer[0] = uint8_t(type);
    buffer[1] = uint8_t(writer.written().size());
    return Bytes(buffer).first(2 + writer.written().size());
}

}  // namespace

Bytes encode(const Hello &m, MessageBuffer &buffer) {
    return message(Type::HELLO, buffer, [&](Writer &w) {
        w.u8(m.protocol);
        w.bytes(m.firmware);
        w.u8(uint8_t(m.hardware_revision));
    });
}

Bytes encode(const Status &m, MessageBuffer &buffer) {
    return message(Type::STATUS, buffer, [&](Writer &w) {
        w.u32(m.uptime_s);
        w.u8(uint8_t(m.aircraft));
        w.u8(uint8_t(m.drones));
        w.u8(uint8_t(m.voice));
        w.u16(m.aircraft_quiet_s);
        w.u16(m.drones_quiet_s);
        w.u16(m.aircraft_count);
        w.u16(m.drone_count);
        w.u32(m.dropped);
    });
}

Bytes encode(const Aircraft &m, MessageBuffer &buffer) {
    return message(Type::AIRCRAFT, buffer, [&](Writer &w) {
        w.u32(m.address);
        w.u8(uint8_t(m.source));
        w.u8(m.address_kind);
        w.u16(m.known);
        w.u16(m.flags);
        w.u32(uint32_t(m.latitude_e7));
        w.u32(uint32_t(m.longitude_e7));
        w.u32(uint32_t(m.baro_altitude_ft));
        w.u32(uint32_t(m.gnss_altitude_ft));
        w.u16(m.direction_deg);
        w.u16(m.speed_kt);
        w.u16(uint16_t(m.vertical_rate_fpm));
        w.u16(m.squawk);
        w.u8(m.category);
        w.u8(m.integrity);
        w.u8(uint8_t(m.signal_dbm));
        w.u16(m.seen_age_ds);
        w.u16(m.position_age_ds);
        w.text(m.callsign, 8);
    });
}

Bytes encode_gone(const Aircraft &m, MessageBuffer &buffer) {
    return message(Type::AIRCRAFT_GONE, buffer, [&](Writer &w) {
        w.u32(m.address);
        w.u8(uint8_t(m.source));
        w.u8(m.address_kind);
    });
}

Bytes encode(const Drone &m, MessageBuffer &buffer) {
    return message(Type::DRONE, buffer, [&](Writer &w) {
        w.u16(m.track);
        w.u8(m.id_kind);
        w.u8(m.craft_kind);
        w.bytes(m.id);
        w.u8(m.links);
        w.u16(m.known);
        w.u8(m.status);
        w.u32(uint32_t(m.latitude_e7));
        w.u32(uint32_t(m.longitude_e7));
        w.u32(uint32_t(m.altitude_dm));
        w.u32(uint32_t(m.height_dm));
        w.u16(m.direction_deg);
        w.u16(m.speed_cms);
        w.u16(uint16_t(m.vertical_speed_cms));
        w.u8(m.operator_kind);
        w.u32(uint32_t(m.operator_latitude_e7));
        w.u32(uint32_t(m.operator_longitude_e7));
        w.u32(uint32_t(m.operator_altitude_dm));
        w.u8(uint8_t(m.signal_dbm));
        w.u16(m.seen_age_ds);
        w.u16(m.position_age_ds);
    });
}

Bytes encode_gone(const Drone &m, MessageBuffer &buffer) {
    return message(Type::DRONE_GONE, buffer, [&](Writer &w) { w.u16(m.track); });
}

Bytes encode(const Audio &m, MessageBuffer &buffer) {
    return message(Type::AUDIO, buffer, [&](Writer &w) {
        w.u16(m.sequence);
        w.u16(uint16_t(m.predictor));
        w.u8(m.step_index);
        w.bytes(m.data);
    });
}

Bytes encode(const Voice &m, MessageBuffer &buffer) {
    return message(Type::VOICE, buffer, [&](Writer &w) {
        w.u32(m.frequency_hz);
        w.u8(uint8_t(m.state));
        w.u8(m.level_dbuv);
        w.u8(m.snr_db);
        w.u8(uint8_t(m.gain));
    });
}

Bytes encode(const Result &m, MessageBuffer &buffer) {
    return message(Type::RESULT, buffer, [&](Writer &w) {
        w.u8(uint8_t(m.command));
        w.u8(uint8_t(m.code));
    });
}

std::optional<Command> decode_command(Bytes data, Code &error) {
    Reader r(data);
    Command command{.type = Type(r.u8())};
    size_t length = r.u8();
    error = Code::BAD_LENGTH;
    if (!r.ok() || length != r.left()) return {};
    switch (command.type) {
    case Type::GET_HELLO:
    case Type::PROGRAM_DRONE_CHIP:
        break;
    case Type::SUBSCRIBE:
    case Type::SET_SQUELCH:
    case Type::SET_GAIN:
        command.value = r.u8();
        break;
    case Type::TUNE:
        command.value = r.u32();
        break;
    case Type::SCAN:
        command.frequency_count = r.u8();
        if (command.frequency_count > command.frequencies.size()) {
            error = Code::OUT_OF_RANGE;
            return {};
        }
        for (size_t i = 0; i < command.frequency_count; i++) command.frequencies[i] = r.u32();
        break;
    default:
        error = Code::UNKNOWN_COMMAND;
        return {};
    }
    // A later version may add fields at the end.
    if (!r.ok()) return {};
    error = Code::OK;
    return command;
}

Bytes encode(const DroneFrame &m, MessageBuffer &buffer) {
    return message(Type::DRONE_CHIP_FRAME, buffer, [&](Writer &w) {
        w.bytes(m.transmitter);
        w.u8(uint8_t(m.link));
        w.u8(uint8_t(m.signal_dbm));
        w.bytes(m.messages);
    });
}

std::optional<DroneFrame> decode_drone_frame(Bytes data) {
    Reader r(data);
    if (Type(r.u8()) != Type::DRONE_CHIP_FRAME) return {};
    r.u8();
    DroneFrame frame;
    Bytes transmitter = r.bytes(6);
    uint8_t link = r.u8();
    frame.signal_dbm = r.i8();
    if (!r.ok() || link > uint8_t(Link::WIFI_NAN)) return {};
    std::copy(transmitter.begin(), transmitter.end(), frame.transmitter.begin());
    frame.link = Link(link);
    frame.messages = r.bytes(r.left());
    return frame;
}

Bytes encode(const DroneChipStatus &m, MessageBuffer &buffer) {
    return message(Type::DRONE_CHIP_STATUS, buffer, [&](Writer &w) {
        w.bytes(m.firmware);
        w.u8(m.radios_ok);
    });
}

std::optional<DroneChipStatus> decode_drone_chip_status(Bytes data) {
    Reader r(data);
    if (Type(r.u8()) != Type::DRONE_CHIP_STATUS) return {};
    r.u8();
    DroneChipStatus status;
    for (uint8_t &part : status.firmware) part = r.u8();
    status.radios_ok = r.u8() != 0;
    if (!r.ok()) return {};
    return status;
}

Bytes encode(const PhoneState &m, MessageBuffer &buffer) {
    return message(Type::PHONE_STATE, buffer, [&](Writer &w) {
        for (uint8_t v : {m.phone, m.session, m.longest, m.received, m.room}) w.u8(v);
    });
}

std::optional<PhoneState> decode_phone_state(Bytes data) {
    Reader r(data);
    if (Type(r.u8()) != Type::PHONE_STATE) return {};
    r.u8();
    PhoneState m;
    for (uint8_t *v : {&m.phone, &m.session, &m.longest, &m.received, &m.room}) *v = r.u8();
    if (!r.ok()) return {};
    return m;
}

Bytes encode(const PhoneCommand &m, MessageBuffer &buffer) {
    return message(Type::PHONE_COMMAND, buffer, [&](Writer &w) {
        w.u8(m.phone);
        w.u8(m.session);
        w.bytes(m.data);
    });
}

std::optional<PhoneCommand> decode_phone_command(Bytes data) {
    Reader r(data);
    if (Type(r.u8()) != Type::PHONE_COMMAND) return {};
    r.u8();
    PhoneCommand m;
    m.phone = r.u8(), m.session = r.u8();
    m.data = r.bytes(r.left());
    if (!r.ok()) return {};
    return m;
}

Bytes encode(const PhonePacket &m, MessageBuffer &buffer) {
    return message(Type::PHONE_PACKET, buffer, [&](Writer &w) {
        for (uint8_t v : {m.phone, m.session, m.number}) w.u8(v);
        w.bytes(m.data);
    });
}

std::optional<PhonePacket> decode_phone_packet(Bytes data) {
    Reader r(data);
    if (Type(r.u8()) != Type::PHONE_PACKET) return {};
    r.u8();
    PhonePacket m;
    for (uint8_t *v : {&m.phone, &m.session, &m.number}) *v = r.u8();
    m.data = r.bytes(r.left());
    if (!r.ok()) return {};
    return m;
}

}  // namespace skywatch
