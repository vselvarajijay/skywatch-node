#include "csbee.h"

#include <cmath>
#include <cstdlib>
#include <limits>

#include "framing.h"

namespace skywatch {

namespace {

constexpr size_t MAX_FIELDS = 24;

struct Fields {
    std::array<std::string_view, MAX_FIELDS> text;
    size_t count = 0;
};

bool split(std::string_view line, Fields &fields) {
    while (fields.count < MAX_FIELDS) {
        size_t comma = line.find(',');
        fields.text[fields.count++] = line.substr(0, comma);
        if (comma == line.npos) return true;
        line.remove_prefix(comma + 1);
    }
    return false;
}

// Returns nothing unless the whole field is a number.
template <typename Convert>
auto number(std::string_view text, Convert convert) -> std::optional<decltype(convert("", nullptr))> {
    char copy[24];
    if (text.empty() || text.size() >= sizeof copy) return {};
    copy[text.copy(copy, text.size())] = 0;
    char *end;
    auto value = convert(copy, &end);
    if (*end) return {};
    return value;
}

std::optional<uint32_t> hex(std::string_view text) {
    auto v = number(text, [](const char *s, char **end) { return std::strtoull(s, end, 16); });
    if (!v || *v > UINT32_MAX) return {};
    return uint32_t(*v);
}

template <typename T>
std::optional<T> integer(std::string_view text) {
    auto v = number(text, [](const char *s, char **end) { return std::strtoll(s, end, 10); });
    if (!v || *v < std::numeric_limits<T>::min() || *v > std::numeric_limits<T>::max()) return {};
    return T(*v);
}

std::optional<int32_t> degrees_e7(std::string_view text, double limit) {
    auto v = number(text, [](const char *s, char **end) { return std::strtod(s, end); });
    if (!v || !(std::fabs(*v) <= limit)) return {};
    return int32_t(std::lround(*v * 1e7));
}

}  // namespace

Line read_csbee(std::string_view line, AircraftReport &report) {
    size_t last = line.rfind(',');
    if (line.size() < 4 || line[0] != '#' || line[2] != ':' || last == line.npos) return Line::BAD;
    // The checksum covers everything before it, including the last comma. It is printed with
    // its two bytes swapped.
    Bytes covered(reinterpret_cast<const uint8_t *>(line.data()), last + 1);
    uint16_t crc = crc16(covered);
    if (hex(line.substr(last + 1)) != uint16_t(crc << 8 | crc >> 8)) return Line::BAD;
    bool uat = line[1] == 'U';
    if (line[1] != 'A' && !uat) return Line::OTHER;

    Fields f;
    if (!split(line.substr(3), f) || f.count < 21) return Line::BAD;
    // The two kinds differ only in the field after the vertical rates.
    size_t shift = uat ? 1 : 0;
    auto address = hex(f.text[0]);
    auto bits = hex(f.text[1]);
    if (!address || !bits) return Line::BAD;

    report = {};
    Aircraft &a = report.aircraft;
    a.address = *address & 0xFFFFFF;
    a.source = uat ? Source::MHZ_978 : Source::MHZ_1090;
    a.address_kind = uat ? uint8_t(*address >> 24) : 0;
    auto bit = [&](int n) { return (*bits >> n & 1) != 0; };
    auto flag = [&](bool on, uint16_t mask) {
        if (on) a.flags |= mask;
    };
    // Take a value only if the module says it is valid and it makes sense.
    auto take = [&](bool valid, auto value, auto &field, uint16_t known) {
        if (!valid || !value) return;
        field = *value;
        a.known |= known;
    };

    flag(bit(0), Aircraft::AIRBORNE);
    if (uat) {
        flag(bit(10), Aircraft::DIRECTION_IS_HEADING);
        flag(bit(11), Aircraft::MAGNETIC_NORTH);
        flag(bit(12), Aircraft::IDENT);
        flag(bit(15), Aircraft::TCAS_ADVISORY);
        flag(a.address_kind == 2 || a.address_kind == 3, Aircraft::REBROADCAST);
        flag(a.address_kind == 4, Aircraft::GROUND_VEHICLE);
        auto emergency = integer<uint8_t>(f.text[13]);
        flag(emergency && *emergency != 0, Aircraft::EMERGENCY);
    } else {
        flag(bit(8), Aircraft::MILITARY);
        flag(bit(9), Aircraft::GROUND_VEHICLE);
        flag(bit(14), Aircraft::DIRECTION_IS_HEADING);
        flag(bit(15), Aircraft::MAGNETIC_NORTH);
        flag(bit(16), Aircraft::IDENT);
        flag(bit(17), Aircraft::ALERT);
        flag(bit(18), Aircraft::TCAS_ADVISORY);
        flag(bit(19), Aircraft::REBROADCAST);
    }

    if (!f.text[2].empty() && f.text[2] != "?" && f.text[2].size() <= 8) {
        f.text[2].copy(a.callsign, 8);
        a.known |= Aircraft::CALLSIGN;
    }
    take(true, integer<uint16_t>(f.text[3]), a.squawk, Aircraft::SQUAWK);
    // The three squawk codes set aside for emergencies.
    if (a.known & Aircraft::SQUAWK)
        flag(a.squawk == 7500 || a.squawk == 7600 || a.squawk == 7700, Aircraft::EMERGENCY);
    if (auto category = integer<int8_t>(f.text[4]); category && *category > 0)
        a.category = uint8_t(*category);

    auto latitude = degrees_e7(f.text[5], 90), longitude = degrees_e7(f.text[6], 180);
    if (bit(3) && latitude && longitude) {
        a.latitude_e7 = *latitude;
        a.longitude_e7 = *longitude;
        a.known |= Aircraft::POSITION;
        report.position_updated = bit(25);
    }
    take(bit(1), integer<int32_t>(f.text[7]), a.baro_altitude_ft, Aircraft::BARO_ALTITUDE);
    take(bit(2), integer<int32_t>(f.text[8]), a.gnss_altitude_ft, Aircraft::GNSS_ALTITUDE);
    take(bit(4), integer<uint16_t>(f.text[9]), a.direction_deg, Aircraft::DIRECTION);
    take(bit(5), integer<uint16_t>(f.text[10]), a.speed_kt, Aircraft::SPEED);
    take(bit(7), integer<int16_t>(f.text[12]), a.vertical_rate_fpm, Aircraft::VERTICAL_RATE);
    take(bit(6), integer<int16_t>(f.text[11]), a.vertical_rate_fpm, Aircraft::VERTICAL_RATE);
    if (auto quality = hex(f.text[13 + shift])) {
        a.integrity = *quality & 0xF;
        a.known |= Aircraft::INTEGRITY;
    }
    if (auto signal = integer<int8_t>(f.text[16 + shift])) a.signal_dbm = *signal;
    // Messages received in the last second: one count on 978 MHz, two on 1090 MHz.
    auto first = integer<uint16_t>(f.text[18 + shift]);
    auto second = integer<uint16_t>(f.text[19]);
    report.heard = (first && *first) || (!uat && second && *second);
    return Line::AIRCRAFT;
}

}  // namespace skywatch
