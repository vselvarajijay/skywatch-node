"""Read the receiver's messages and build commands. None means that a value is not known."""

import struct
from dataclasses import dataclass

PROTOCOL_VERSION = 1

HEALTH = ("off", "starting", "working", "fault")
AIRCRAFT_FLAGS = (
    "airborne",
    "directionIsHeading",
    "magneticNorth",
    "ident",
    "alert",
    "tcasAdvisory",
    "military",
    "groundVehicle",
    "rebroadcast",
    "emergency",
)
ID_KINDS = ("none", "serial", "registration", "utm", "session")
DRONE_LINKS = ("bluetooth4", "bluetooth5", "wifiBeacon", "wifiNan")
DRONE_STATUSES = ("undeclared", "ground", "airborne", "emergency", "remoteIdFailure")
OPERATOR_KINDS = ("takeoff", "live", "fixed")
VOICE_STATES = ("off", "quiet", "receiving", "scanning")
GAINS = ("auto", "high", "low")
RESULT_CODES = ("ok", "unknownCommand", "badLength", "outOfRange", "notAllowed")


@dataclass(frozen=True)
class Hello:
    protocol: int
    firmware: str
    hardware_revision: str  # "S" for the simulated receiver


@dataclass(frozen=True)
class Status:
    uptime_seconds: int
    aircraft: str
    drones: str
    voice: str
    aircraft_quiet_seconds: int | None
    drones_quiet_seconds: int | None
    aircraft_count: int
    drone_count: int
    dropped: int


@dataclass(frozen=True)
class Aircraft:
    id: str  # the same for all messages about one contact
    address: str
    source: str
    address_kind: int
    callsign: str | None
    squawk: str | None
    category: int
    latitude: float | None
    longitude: float | None
    baro_altitude_feet: int | None
    gnss_altitude_feet: int | None
    direction_degrees: int | None
    speed_knots: int | None
    vertical_rate_feet_per_minute: int | None
    integrity: int | None
    signal_dbm: int
    seen_age_seconds: float | None
    position_age_seconds: float | None
    flags: tuple[str, ...]


@dataclass(frozen=True)
class AircraftGone:
    id: str


@dataclass(frozen=True)
class Drone:
    track: int
    id: str | None
    id_kind: str
    craft_kind: int
    links: tuple[str, ...]
    status: str
    latitude: float | None
    longitude: float | None
    altitude_meters: float | None
    height_meters: float | None
    height_above_ground: bool  # otherwise above the takeoff point
    direction_degrees: int | None
    speed_meters_per_second: float | None
    vertical_speed_meters_per_second: float | None
    operator_kind: str
    # Where a person stands. Hide it unless the user asks for it.
    operator_latitude: float | None
    operator_longitude: float | None
    operator_altitude_meters: float | None
    signal_dbm: int
    seen_age_seconds: float | None
    position_age_seconds: float | None


@dataclass(frozen=True)
class DroneGone:
    track: int


@dataclass(frozen=True)
class Audio:
    sequence: int
    samples: tuple[int, ...]  # 8000 a second, 16 bits


@dataclass(frozen=True)
class Voice:
    frequency_hz: int
    state: str
    level_dbuv: int
    snr_db: int
    gain: str


@dataclass(frozen=True)
class Result:
    command: int
    code: str


Message = Hello | Status | Aircraft | AircraftGone | Drone | DroneGone | Audio | Voice | Result


def _name(names, value):
    """A later firmware may send values that this version has no name for."""
    return names[value] if value < len(names) else names[0]


def _names(names, bits):
    return tuple(name for i, name in enumerate(names) if bits >> i & 1)


def _text(data):
    return data.split(b"\0")[0].decode("ascii", "replace").strip()


def _age(value, scale=10):
    return None if value == 0xFFFF else value / scale


def _quiet(value):
    return None if value == 0xFFFF else value


def _aircraft_id(address, source, kind):
    band = "978" if source == 1 else "1090"
    return ":".join([band, *([str(kind)] if kind else []), f"{address:06X}"])


def _hello(payload):
    protocol, major, minor, patch, revision = struct.unpack_from("<5B", payload)
    return Hello(protocol, f"{major}.{minor}.{patch}", chr(revision))


def _status(payload):
    uptime, aircraft, drones, voice, *quiet, planes, crafts, dropped = struct.unpack_from(
        "<I3B4HI", payload
    )
    health = (_name(HEALTH, value) for value in (aircraft, drones, voice))
    return Status(uptime, *health, *map(_quiet, quiet), planes, crafts, dropped)


def _aircraft(payload):
    (
        address, source, kind, known, flags, latitude, longitude, baro, gnss, direction, speed,
        rate, squawk, category, integrity, signal, seen, position, callsign,
    ) = struct.unpack_from("<I2B2H4i2HhH2Bb2H8s", payload)  # fmt: skip

    def if_known(bit, value):
        return value if known >> bit & 1 else None

    return Aircraft(
        id=_aircraft_id(address, source, kind),
        address=f"{address:06X}",
        source="978" if source == 1 else "1090",
        address_kind=kind,
        callsign=if_known(6, _text(callsign)),
        squawk=if_known(7, f"{squawk:04}"),
        category=category,
        latitude=if_known(0, latitude / 1e7),
        longitude=if_known(0, longitude / 1e7),
        baro_altitude_feet=if_known(1, baro),
        gnss_altitude_feet=if_known(2, gnss),
        direction_degrees=if_known(3, direction),
        speed_knots=if_known(4, speed),
        vertical_rate_feet_per_minute=if_known(5, rate),
        integrity=if_known(8, integrity),
        signal_dbm=signal,
        seen_age_seconds=_age(seen),
        position_age_seconds=_age(position),
        flags=_names(AIRCRAFT_FLAGS, flags),
    )


def _drone(payload):
    (
        track, id_kind, craft_kind, raw_id, links, known, status, latitude, longitude, altitude,
        height, direction, speed, climb, operator_kind, operator_latitude, operator_longitude,
        operator_altitude, signal, seen, position,
    ) = struct.unpack_from("<H2B20sBHB4i2HhB3ib2H", payload)  # fmt: skip

    def if_known(bit, value):
        return value if known >> bit & 1 else None

    kind = _name(ID_KINDS, id_kind)
    return Drone(
        track=track,
        id=if_known(0, _text(raw_id) if kind in ("serial", "registration") else raw_id.hex()),
        id_kind=kind,
        craft_kind=craft_kind,
        links=_names(DRONE_LINKS, links),
        status=_name(DRONE_STATUSES, status),
        latitude=if_known(1, latitude / 1e7),
        longitude=if_known(1, longitude / 1e7),
        altitude_meters=if_known(2, altitude / 10),
        height_meters=if_known(3, height / 10),
        height_above_ground=bool(known >> 9 & 1),
        direction_degrees=if_known(5, direction),
        speed_meters_per_second=if_known(4, speed / 100),
        vertical_speed_meters_per_second=if_known(6, climb / 100),
        operator_kind=_name(OPERATOR_KINDS, operator_kind),
        operator_latitude=if_known(7, operator_latitude / 1e7),
        operator_longitude=if_known(7, operator_longitude / 1e7),
        operator_altitude_meters=if_known(8, operator_altitude / 10),
        signal_dbm=signal,
        seen_age_seconds=_age(seen),
        position_age_seconds=_age(position),
    )


STEPS = (
    7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66,
    73, 80, 88, 97, 107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449,
    494, 544, 598, 658, 724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272,
    2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442,
    11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767,
)  # fmt: skip
INDEX_CHANGE = (-1, -1, -1, -1, 2, 4, 6, 8)


def _audio(payload):
    """IMA ADPCM."""
    sequence, predictor, index, data = struct.unpack_from("<HhB80s", payload)
    index = min(index, 88)
    samples = []
    for byte in data:
        for code in (byte & 0xF, byte >> 4):
            step = STEPS[index]
            change = step >> 3
            if code & 4:
                change += step
            if code & 2:
                change += step >> 1
            if code & 1:
                change += step >> 2
            predictor = max(-32768, min(32767, predictor + (-change if code & 8 else change)))
            index = max(0, min(88, index + INDEX_CHANGE[code & 7]))
            samples.append(predictor)
    return Audio(sequence, tuple(samples))


def _voice(payload):
    frequency, state, level, snr, gain = struct.unpack_from("<I4B", payload)
    return Voice(frequency, _name(VOICE_STATES, state), level, snr, _name(GAINS, gain))


def _result(payload):
    command, code = struct.unpack_from("<2B", payload)
    return Result(command, RESULT_CODES[code] if code < len(RESULT_CODES) else "unknown")


READERS = {
    0x01: _hello,
    0x02: _status,
    0x10: _aircraft,
    0x11: lambda payload: AircraftGone(_aircraft_id(*struct.unpack_from("<I2B", payload))),
    0x20: _drone,
    0x21: lambda payload: DroneGone(*struct.unpack_from("<H", payload)),
    0x30: _audio,
    0x31: _voice,
    0x40: _result,
}


def decode(packet: bytes) -> list[Message]:
    """Read all messages in one packet. Skips what is damaged or unknown."""
    messages = []
    at = 0
    while at + 2 <= len(packet):
        end = at + 2 + packet[at + 1]
        if end > len(packet):
            break
        reader = READERS.get(packet[at])
        if reader:
            try:
                messages.append(reader(packet[at + 2 : end]))
            except struct.error:
                pass  # too short
        at = end
    return messages


class commands:
    """Build commands. Receiver has a method for each."""

    @staticmethod
    def get_hello() -> bytes:
        return b"\x80\0"

    @staticmethod
    def subscribe(*, aircraft=False, drones=False, voice=False, audio=False) -> bytes:
        return bytes((0x81, 1, aircraft | drones << 1 | voice << 2 | audio << 3))

    @staticmethod
    def tune(hz: int) -> bytes:
        return struct.pack("<2BI", 0x82, 4, hz)

    @staticmethod
    def scan(hz: list[int]) -> bytes:
        return struct.pack(f"<3B{len(hz)}I", 0x83, 1 + 4 * len(hz), len(hz), *hz)

    @staticmethod
    def set_squelch(snr_db: int) -> bytes:
        return bytes((0x84, 1, snr_db))

    @staticmethod
    def set_gain(gain: str) -> bytes:
        return bytes((0x85, 1, GAINS.index(gain)))

    @staticmethod
    def program_drone_chip() -> bytes:
        return b"\x86\0"
