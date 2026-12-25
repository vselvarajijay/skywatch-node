// Writes sdk/test-vectors.json: messages as the receiver sends them, and what an SDK has to
// make of them. With --check, compares the file with what it would write.
#include <cstdio>
#include <cstring>
#include <fstream>
#include <sstream>
#include <string>

#include "audio.h"
#include "framing.h"
#include "protocol.h"

using namespace skywatch;

namespace {

std::string output;

std::string hex(Bytes data) {
    std::string text;
    char part[3];
    for (uint8_t byte : data) {
        snprintf(part, sizeof part, "%02x", byte);
        text += part;
    }
    return text;
}

void add(const char *name, const char *type, Bytes message, const std::string &expected) {
    std::array<uint8_t, MAX_FRAME> frame;
    if (output.back() == '}') output += ",";
    output += std::string("\n    {\"name\": \"") + name + "\", \"type\": \"" + type +
              "\",\n     \"message\": \"" + hex(message) + "\",\n     \"frame\": \"" +
              hex(encode_frame(message, frame)) + "\",\n     \"expected\": {" + expected + "}}";
}

void messages() {
    MessageBuffer buffer;
    add("hello", "hello",
        encode(Hello{.firmware = {1, 2, 3}, .hardware_revision = 'B'}, buffer),
        R"("protocol": 1, "firmware": "1.2.3", "hardwareRevision": "B")");
    add("status", "status",
        encode(Status{.uptime_s = 3600, .aircraft = Health::WORKING, .drones = Health::FAULT,
                      .voice = Health::OFF, .aircraft_quiet_s = 2, .aircraft_count = 41,
                      .drone_count = 1, .dropped = 7},
               buffer),
        R"("uptimeSeconds": 3600, "aircraft": "working", "drones": "fault", "voice": "off", )"
        R"("aircraftQuietSeconds": 2, "dronesQuietSeconds": null, "aircraftCount": 41, )"
        R"("droneCount": 1, "dropped": 7)");

    Aircraft full{.address = 0x3C65AC, .known = 0x1FF,
                  .flags = Aircraft::AIRBORNE | Aircraft::IDENT, .latitude_e7 = 376187800,
                  .longitude_e7 = -1223751200, .baro_altitude_ft = 5000,
                  .gnss_altitude_ft = 5150, .direction_deg = 280, .speed_kt = 214,
                  .vertical_rate_fpm = -1344, .squawk = 21, .category = 3, .integrity = 8,
                  .signal_dbm = -72, .seen_age_ds = 0, .position_age_ds = 12,
                  .callsign = "DLH456"};
    add("aircraft with everything", "aircraft", encode(full, buffer),
        R"("id": "1090:3C65AC", "address": "3C65AC", "source": "1090", "addressKind": 0, )"
        R"("callsign": "DLH456", "squawk": "0021", "category": 3, "latitude": 37.61878, )"
        R"("longitude": -122.37512, "baroAltitudeFeet": 5000, "gnssAltitudeFeet": 5150, )"
        R"("directionDegrees": 280, "speedKnots": 214, "verticalRateFeetPerMinute": -1344, )"
        R"("integrity": 8, "signalDbm": -72, "seenAgeSeconds": 0, "positionAgeSeconds": 1.2, )"
        R"("flags": ["airborne", "ident"])");
    add("aircraft with nothing known", "aircraft",
        encode(Aircraft{.address = 0x00000A, .address_kind = 1, .source = Source::MHZ_978,
                        .flags = Aircraft::EMERGENCY | Aircraft::REBROADCAST, .signal_dbm = -95,
                        .seen_age_ds = 599},
               buffer),
        R"("id": "978:1:00000A", "address": "00000A", "source": "978", "addressKind": 1, )"
        R"("callsign": null, "squawk": null, "category": 0, "latitude": null, )"
        R"("longitude": null, "baroAltitudeFeet": null, "gnssAltitudeFeet": null, )"
        R"("directionDegrees": null, "speedKnots": null, "verticalRateFeetPerMinute": null, )"
        R"("integrity": null, "signalDbm": -95, "seenAgeSeconds": 59.9, )"
        R"("positionAgeSeconds": null, "flags": ["rebroadcast", "emergency"])");
    add("aircraft gone", "aircraftGone", encode_gone(full, buffer), R"("id": "1090:3C65AC")");

    Drone drone{.track = 7, .id_kind = 1, .craft_kind = 2, .links = 0b101, .known = 0x3FF,
                .status = 2, .latitude_e7 = 377793000, .longitude_e7 = -1224193000,
                .altitude_dm = 955, .height_dm = 600, .direction_deg = 215, .speed_cms = 1250,
                .vertical_speed_cms = -150, .operator_kind = 1,
                .operator_latitude_e7 = 377785000, .operator_longitude_e7 = -1224200000,
                .operator_altitude_dm = 350, .signal_dbm = -61, .seen_age_ds = 0,
                .position_age_ds = 0};
    memcpy(drone.id.data(), "1581F4FEST01", 12);
    add("drone with everything", "drone", encode(drone, buffer),
        R"("track": 7, "id": "1581F4FEST01", "idKind": "serial", "craftKind": 2, )"
        R"("links": ["bluetooth4", "wifiBeacon"], "status": "airborne", "latitude": 37.7793, )"
        R"("longitude": -122.4193, "altitudeMeters": 95.5, "heightMeters": 60, )"
        R"("heightAboveGround": true, "directionDegrees": 215, "speedMetersPerSecond": 12.5, )"
        R"("verticalSpeedMetersPerSecond": -1.5, "operatorKind": "live", )"
        R"("operatorLatitude": 37.7785, "operatorLongitude": -122.42, )"
        R"("operatorAltitudeMeters": 35, "signalDbm": -61, "seenAgeSeconds": 0, )"
        R"("positionAgeSeconds": 0)");
    Drone unknown{.track = 8, .id_kind = 3, .links = 0b1000, .known = Drone::ID,
                  .signal_dbm = -88, .seen_age_ds = 0};
    for (uint8_t i = 0; i < 16; i++) unknown.id[i] = uint8_t(i * 17);
    add("drone with only a session ID", "drone", encode(unknown, buffer),
        R"("track": 8, "id": "00112233445566778899aabbccddeeff00000000", "idKind": "utm", )"
        R"("craftKind": 0, "links": ["wifiNan"], "status": "undeclared", "latitude": null, )"
        R"("longitude": null, "altitudeMeters": null, "heightMeters": null, )"
        R"("heightAboveGround": false, "directionDegrees": null, "speedMetersPerSecond": null, )"
        R"("verticalSpeedMetersPerSecond": null, "operatorKind": "takeoff", )"
        R"("operatorLatitude": null, "operatorLongitude": null, "operatorAltitudeMeters": null, )"
        R"("signalDbm": -88, "seenAgeSeconds": 0, "positionAgeSeconds": null)");
    add("drone gone", "droneGone", encode_gone(drone, buffer), R"("track": 7)");

    AdpcmEncoder encoder;
    std::array<int16_t, AUDIO_SAMPLES> samples;
    Audio audio;
    for (int block = 0; block < 2; block++) {
        for (size_t i = 0; i < samples.size(); i++) samples[i] = i / 10 % 2 ? 9000 : -9000;
        encoder.encode(samples, audio);
    }
    decode_adpcm(audio, samples);
    std::string values;
    for (int16_t s : samples) values += (values.empty() ? "" : ", ") + std::to_string(s);
    add("audio", "audio", encode(audio, buffer),
        "\"sequence\": 1, \"samples\": [" + values + "]");

    add("voice", "voice",
        encode(Voice{.frequency_hz = 120500000, .state = VoiceState::RECEIVING, .level_dbuv = 55,
                     .snr_db = 21, .gain = Gain::LOW},
               buffer),
        R"("frequencyHz": 120500000, "state": "receiving", "levelDbuv": 55, "snrDb": 21, )"
        R"("gain": "low")");
    add("result", "result", encode(Result{Type::TUNE, Code::OUT_OF_RANGE}, buffer),
        R"("command": 130, "code": "outOfRange")");
}

void add_command(const char *name, Type type, std::initializer_list<uint8_t> bytes,
                 std::initializer_list<uint32_t> words = {}) {
    std::array<uint8_t, 100> buffer;
    Writer w(buffer);
    w.u8(uint8_t(type));
    w.u8(uint32_t(bytes.size() + 4 * words.size()));
    for (uint8_t v : bytes) w.u8(v);
    for (uint32_t v : words) w.u32(v);
    Code error;
    if (!decode_command(w.written(), error)) abort();  // the receiver must accept it
    if (output.back() != '[') output += ",";
    output += std::string("\n    {\"name\": \"") + name + "\", \"message\": \"" + hex(w.written()) + "\"}";
}

void commands() {
    add_command("getHello", Type::GET_HELLO, {});
    add_command("subscribe to everything", Type::SUBSCRIBE, {15});
    add_command("tune 120.5 MHz", Type::TUNE, {}, {120500000});
    add_command("scan 118.0 and 121.5 MHz", Type::SCAN, {2}, {118000000, 121500000});
    add_command("squelch 10 dB", Type::SET_SQUELCH, {10});
    add_command("gain low", Type::SET_GAIN, {2});
}

}  // namespace

int main(int argc, char **argv) {
    output = "{\n  \"messages\": [";
    messages();
    output += "\n  ],\n  \"commands\": [";
    commands();
    output += "\n  ]\n}\n";
    if (argc == 3 && std::string(argv[1]) == "--check") {
        std::stringstream saved;
        saved << std::ifstream(argv[2]).rdbuf();
        if (saved.str() == output) return 0;
        fprintf(stderr, "%s is out of date. Run `make vectors`.\n", argv[2]);
        return 1;
    }
    fputs(output.c_str(), stdout);
}
