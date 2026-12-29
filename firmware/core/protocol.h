// The messages between the receiver and its clients. docs/protocol.md is the specification,
// and protocol/vectors.json holds examples that this code and every SDK are tested against.
#pragma once

#include <array>
#include <optional>

#include "bytes.h"

namespace skywatch {

constexpr uint8_t PROTOCOL_VERSION = 1;
constexpr uint8_t FIRMWARE[3] = {0, 1, 0};  // the version of both programs
constexpr uint16_t AGE_UNKNOWN = 0xFFFF;

enum class Type : uint8_t {
    HELLO = 0x01,
    STATUS = 0x02,
    AIRCRAFT = 0x10,
    AIRCRAFT_GONE = 0x11,
    DRONE = 0x20,
    DRONE_GONE = 0x21,
    AUDIO = 0x30,
    VOICE = 0x31,
    RESULT = 0x40,
    // Between the two chips on the board only
    DRONE_CHIP_FRAME = 0x60,
    DRONE_CHIP_STATUS = 0x61,
    PHONE_STATE = 0x62,
    PHONE_COMMAND = 0x63,
    PHONE_PACKET = 0x64,
    // Commands
    GET_HELLO = 0x80,
    SUBSCRIBE = 0x81,
    TUNE = 0x82,
    SCAN = 0x83,
    SET_SQUELCH = 0x84,
    SET_GAIN = 0x85,
    PROGRAM_DRONE_CHIP = 0x86,
};

struct Hello {
    uint8_t protocol = PROTOCOL_VERSION;
    uint8_t firmware[3] = {FIRMWARE[0], FIRMWARE[1], FIRMWARE[2]};
    char hardware_revision = '?';
};

enum class Health : uint8_t { OFF, STARTING, WORKING, FAULT };

struct Status {
    uint32_t uptime_s = 0;
    Health aircraft = Health::OFF, drones = Health::OFF, voice = Health::OFF;
    uint16_t aircraft_quiet_s = AGE_UNKNOWN;  // since anything was heard on 978 or 1090 MHz
    uint16_t drones_quiet_s = AGE_UNKNOWN;
    uint16_t aircraft_count = 0, drone_count = 0;
    uint32_t dropped = 0;  // messages this client missed because the link was too slow
};

enum class Source : uint8_t { MHZ_1090, MHZ_978 };

struct Aircraft {
    enum Known : uint16_t {
        POSITION = 1 << 0,
        BARO_ALTITUDE = 1 << 1,
        GNSS_ALTITUDE = 1 << 2,
        DIRECTION = 1 << 3,
        SPEED = 1 << 4,
        VERTICAL_RATE = 1 << 5,
        CALLSIGN = 1 << 6,
        SQUAWK = 1 << 7,
        INTEGRITY = 1 << 8,
    };
    enum Flags : uint16_t {
        AIRBORNE = 1 << 0,
        DIRECTION_IS_HEADING = 1 << 1,
        MAGNETIC_NORTH = 1 << 2,
        IDENT = 1 << 3,
        ALERT = 1 << 4,
        TCAS_ADVISORY = 1 << 5,
        MILITARY = 1 << 6,
        GROUND_VEHICLE = 1 << 7,
        REBROADCAST = 1 << 8,
        EMERGENCY = 1 << 9,
    };
    uint32_t address = 0;
    uint8_t address_kind = 0;
    Source source = Source::MHZ_1090;
    uint16_t known = 0, flags = 0;
    int32_t latitude_e7 = 0, longitude_e7 = 0;
    int32_t baro_altitude_ft = 0, gnss_altitude_ft = 0;
    uint16_t direction_deg = 0, speed_kt = 0;
    int16_t vertical_rate_fpm = 0;
    uint16_t squawk = 0;  // its four digits as a decimal number
    uint8_t category = 0;
    uint8_t integrity = 0;  // navigation integrity category, 0 to 11
    int8_t signal_dbm = 0;
    uint16_t seen_age_ds = AGE_UNKNOWN, position_age_ds = AGE_UNKNOWN;  // tenths of a second
    char callsign[9] = {};
};

struct Drone {
    enum Known : uint16_t {
        ID = 1 << 0,
        POSITION = 1 << 1,
        ALTITUDE = 1 << 2,
        HEIGHT = 1 << 3,
        SPEED = 1 << 4,
        DIRECTION = 1 << 5,
        VERTICAL_SPEED = 1 << 6,
        OPERATOR_POSITION = 1 << 7,
        OPERATOR_ALTITUDE = 1 << 8,
        HEIGHT_ABOVE_GROUND = 1 << 9,  // otherwise height is above the takeoff point
    };
    uint16_t track = 0;  // the receiver's own number for this transmitter
    uint8_t id_kind = 0, craft_kind = 0;
    std::array<uint8_t, 20> id{};  // text for a serial number or registration, otherwise bytes
    uint8_t links = 0;  // 1 << Link, for each way it was heard
    uint16_t known = 0;
    uint8_t status = 0;
    int32_t latitude_e7 = 0, longitude_e7 = 0;
    int32_t altitude_dm = 0, height_dm = 0;
    uint16_t direction_deg = 0, speed_cms = 0;
    int16_t vertical_speed_cms = 0;
    uint8_t operator_kind = 0;
    int32_t operator_latitude_e7 = 0, operator_longitude_e7 = 0;
    int32_t operator_altitude_dm = 0;
    int8_t signal_dbm = 0;
    uint16_t seen_age_ds = AGE_UNKNOWN, position_age_ds = AGE_UNKNOWN;
};

enum class Link : uint8_t { BLUETOOTH_4, BLUETOOTH_5, WIFI_BEACON, WIFI_NAN };

constexpr size_t AUDIO_SAMPLES = 160;  // 20 ms at 8 kHz

struct Audio {
    uint16_t sequence = 0;
    int16_t predictor = 0;
    uint8_t step_index = 0;
    std::array<uint8_t, AUDIO_SAMPLES / 2> data{};
};

enum class VoiceState : uint8_t { OFF, QUIET, RECEIVING, SCANNING };
enum class Gain : uint8_t { AUTO, HIGH, LOW };

struct Voice {
    uint32_t frequency_hz = 0;
    VoiceState state = VoiceState::OFF;
    uint8_t level_dbuv = 0, snr_db = 0;
    Gain gain = Gain::HIGH;  // the one in use, never AUTO
};

enum class Code : uint8_t { OK, UNKNOWN_COMMAND, BAD_LENGTH, OUT_OF_RANGE, NOT_ALLOWED };

struct Result {
    Type command = Type::RESULT;
    Code code = Code::OK;
};

// What a client asks for with SUBSCRIBE.
enum Subscription : uint8_t { AIRCRAFT = 1, DRONES = 2, VOICE = 4, AUDIO = 8 };

struct Command {
    Type type;
    uint32_t value = 0;
    std::array<uint32_t, 16> frequencies{};
    uint8_t frequency_count = 0;
};

using MessageBuffer = std::array<uint8_t, 2 + 255>;

Bytes encode(const Hello &, MessageBuffer &);
Bytes encode(const Status &, MessageBuffer &);
Bytes encode(const Aircraft &, MessageBuffer &);
Bytes encode_gone(const Aircraft &, MessageBuffer &);
Bytes encode(const Drone &, MessageBuffer &);
Bytes encode_gone(const Drone &, MessageBuffer &);
Bytes encode(const Audio &, MessageBuffer &);
Bytes encode(const Voice &, MessageBuffer &);
Bytes encode(const Result &, MessageBuffer &);

// Read one command. On an error, `error` says why and the result is empty.
std::optional<Command> decode_command(Bytes message, Code &error);

// What the drone chip heard from one transmitter: a Remote ID message or a pack of them.
struct DroneFrame {
    std::array<uint8_t, 6> transmitter{};
    Link link = Link::BLUETOOTH_4;
    int8_t signal_dbm = 0;
    Bytes messages;
};
Bytes encode(const DroneFrame &, MessageBuffer &);
std::optional<DroneFrame> decode_drone_frame(Bytes message);

struct DroneChipStatus {
    uint8_t firmware[3] = {FIRMWARE[0], FIRMWARE[1], FIRMWARE[2]};
    bool radios_ok = false;
};
Bytes encode(const DroneChipStatus &, MessageBuffer &);
std::optional<DroneChipStatus> decode_drone_chip_status(Bytes message);

// Between the chips, for the phones that are connected to the drone chip. phone_link.h uses them.
constexpr size_t MAX_PHONE_PACKET = 244;  // one Bluetooth notification

struct PhoneState {
    uint8_t phone = 0;     // 0 to 2
    uint8_t session = 0;   // changes with every connection, 0 if nobody is connected
    uint8_t longest = 0;   // packet this phone can take, 0 until it asks for notifications
    uint8_t received = 0;  // number of the packet after the last one that arrived
    uint8_t room = 0;      // packets that fit after that one
    bool operator==(const PhoneState &) const = default;
};
Bytes encode(const PhoneState &, MessageBuffer &);
std::optional<PhoneState> decode_phone_state(Bytes message);

struct PhoneCommand {
    uint8_t phone = 0, session = 0;
    Bytes data;
};
Bytes encode(const PhoneCommand &, MessageBuffer &);
std::optional<PhoneCommand> decode_phone_command(Bytes message);

struct PhonePacket {
    uint8_t phone = 0, session = 0, number = 0;
    Bytes data;
};
Bytes encode(const PhonePacket &, MessageBuffer &);
std::optional<PhonePacket> decode_phone_packet(Bytes message);

}  // namespace skywatch
