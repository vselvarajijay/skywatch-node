import Foundation

/// Read all messages in one packet. Skips what is damaged or unknown.
public func decode(_ packet: some Collection<UInt8>) -> [Message] {
    let bytes = Array(packet)
    var messages: [Message] = []
    var at = 0
    while at + 2 <= bytes.count {
        let end = at + 2 + Int(bytes[at + 1])
        if end > bytes.count { break }
        var fields = Fields(bytes: bytes[(at + 2)..<end])
        if let message = read(type: bytes[at], &fields), !fields.failed { messages.append(message) }
        at = end
    }
    return messages
}

/// Reading past the end gives zeros and sets `failed`.
private struct Fields {
    var bytes: ArraySlice<UInt8>
    var failed = false

    mutating func raw(_ count: Int) -> ArraySlice<UInt8> {
        guard bytes.count >= count else {
            failed = true
            return ArraySlice(repeating: 0, count: count)
        }
        defer { bytes = bytes.dropFirst(count) }
        return bytes.prefix(count)
    }
    private mutating func number<T: FixedWidthInteger>(_: T.Type) -> T {
        raw(T.bitWidth / 8).reversed().reduce(0) { $0 << 8 | T(truncatingIfNeeded: $1) }
    }
    mutating func u8() -> Int { Int(number(UInt8.self)) }
    mutating func byte() -> UInt8 { number(UInt8.self) }
    mutating func i8() -> Int { Int(number(Int8.self)) }
    mutating func u16() -> Int { Int(number(UInt16.self)) }
    mutating func i16() -> Int { Int(number(Int16.self)) }
    mutating func u32() -> Int { Int(number(UInt32.self)) }
    mutating func i32() -> Int { Int(number(Int32.self)) }
    mutating func text(_ count: Int) -> String { SkywatchKit.text(raw(count)) }
    mutating func age() -> Double? {
        let tenths = u16()
        return tenths == 0xFFFF ? nil : Double(tenths) / 10
    }
    mutating func quiet() -> Int? {
        let seconds = u16()
        return seconds == 0xFFFF ? nil : seconds
    }
}

private func text(_ bytes: ArraySlice<UInt8>) -> String {
    String(decoding: bytes.prefix { $0 != 0 }, as: UTF8.self).trimmingCharacters(in: .whitespaces)
}

private func aircraftID(_ f: inout Fields) -> (String, Aircraft.Source, Int, String) {
    let address = String(format: "%06X", f.u32())
    let source: Aircraft.Source = f.u8() == 1 ? .mhz978 : .mhz1090
    let kind = f.u8()
    let id = [source.rawValue] + (kind == 0 ? [] : [String(kind)]) + [address]
    return (address, source, kind, id.joined(separator: ":"))
}

private func read(type: UInt8, _ f: inout Fields) -> Message? {
    // A later firmware may send values that this version has no name for.
    switch type {
    case 0x01:
        return .hello(
            Hello(
                protocolVersion: f.u8(), firmware: "\(f.u8()).\(f.u8()).\(f.u8())",
                hardwareRevision: String(UnicodeScalar(f.byte()))))
    case 0x02:
        return .status(
            Status(
                uptimeSeconds: f.u32(), aircraft: Health(rawValue: f.byte()) ?? .off,
                drones: Health(rawValue: f.byte()) ?? .off, voice: Health(rawValue: f.byte()) ?? .off,
                aircraftQuietSeconds: f.quiet(), dronesQuietSeconds: f.quiet(),
                aircraftCount: f.u16(), droneCount: f.u16(), dropped: f.u32()))
    case 0x10: return .aircraft(readAircraft(&f))
    case 0x11: return .aircraftGone(id: aircraftID(&f).3)
    case 0x20: return .drone(readDrone(&f))
    case 0x21: return .droneGone(track: f.u16())
    case 0x30: return .audio(readAudio(&f))
    case 0x31:
        return .voice(
            Voice(
                frequencyHz: f.u32(), state: Voice.State(rawValue: f.byte()) ?? .off,
                levelDbuv: f.u8(), snrDb: f.u8(), gain: Gain(rawValue: f.byte()) ?? .auto))
    case 0x40:
        return .result(command: f.byte(), code: ResultCode(rawValue: f.byte()) ?? .unknown)
    default: return nil
    }
}

private func readAircraft(_ f: inout Fields) -> Aircraft {
    let (address, source, kind, id) = aircraftID(&f)
    let known = f.u16()
    func ifKnown<T>(_ bit: Int, _ value: T) -> T? { known >> bit & 1 == 1 ? value : nil }
    let flags = Aircraft.Flags(rawValue: UInt16(f.u16()))
    let latitude = Double(f.i32()) / 1e7, longitude = Double(f.i32()) / 1e7
    let baro = f.i32(), gnss = f.i32(), direction = f.u16(), speed = f.u16(), rate = f.i16()
    let squawk = String(format: "%04d", f.u16()), category = f.u8(), integrity = f.u8()
    let signal = f.i8(), seen = f.age(), position = f.age(), callsign = f.text(8)
    return Aircraft(
        id: id, address: address, source: source, addressKind: kind,
        callsign: ifKnown(6, callsign), squawk: ifKnown(7, squawk), category: category,
        latitude: ifKnown(0, latitude), longitude: ifKnown(0, longitude),
        baroAltitudeFeet: ifKnown(1, baro), gnssAltitudeFeet: ifKnown(2, gnss),
        directionDegrees: ifKnown(3, direction), speedKnots: ifKnown(4, speed),
        verticalRateFeetPerMinute: ifKnown(5, rate), integrity: ifKnown(8, integrity),
        signalDbm: signal, seenAgeSeconds: seen, positionAgeSeconds: position, flags: flags)
}

private func readDrone(_ f: inout Fields) -> Drone {
    let track = f.u16(), kind = Drone.IDKind(rawValue: f.byte()) ?? .none, craft = f.u8()
    let rawID = f.raw(20), links = Drone.Links(rawValue: f.byte()), known = f.u16()
    func ifKnown<T>(_ bit: Int, _ value: T) -> T? { known >> bit & 1 == 1 ? value : nil }
    let id =
        kind == .serial || kind == .registration
        ? text(rawID) : rawID.map { String(format: "%02x", $0) }.joined()
    let status = Drone.Status(rawValue: f.byte()) ?? .undeclared
    let latitude = Double(f.i32()) / 1e7, longitude = Double(f.i32()) / 1e7
    let altitude = Double(f.i32()) / 10, height = Double(f.i32()) / 10
    let direction = f.u16(), speed = Double(f.u16()) / 100, climb = Double(f.i16()) / 100
    let operatorKind = Drone.OperatorKind(rawValue: f.byte()) ?? .takeoff
    let operatorLatitude = Double(f.i32()) / 1e7, operatorLongitude = Double(f.i32()) / 1e7
    let operatorAltitude = Double(f.i32()) / 10
    return Drone(
        track: track, remoteID: ifKnown(0, id), idKind: kind, craftKind: craft, links: links,
        status: status, latitude: ifKnown(1, latitude), longitude: ifKnown(1, longitude),
        altitudeMeters: ifKnown(2, altitude), heightMeters: ifKnown(3, height),
        heightAboveGround: known >> 9 & 1 == 1, directionDegrees: ifKnown(5, direction),
        speedMetersPerSecond: ifKnown(4, speed), verticalSpeedMetersPerSecond: ifKnown(6, climb),
        operatorKind: operatorKind, operatorLatitude: ifKnown(7, operatorLatitude),
        operatorLongitude: ifKnown(7, operatorLongitude),
        operatorAltitudeMeters: ifKnown(8, operatorAltitude), signalDbm: f.i8(),
        seenAgeSeconds: f.age(), positionAgeSeconds: f.age())
}

private let steps = [
    7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73,
    80, 88, 97, 107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494,
    544, 598, 658, 724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499,
    2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487,
    12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767,
]
private let indexChange = [-1, -1, -1, -1, 2, 4, 6, 8]

/// IMA ADPCM.
private func readAudio(_ f: inout Fields) -> Audio {
    let sequence = UInt16(f.u16())
    var predictor = f.i16(), index = min(f.u8(), 88)
    var samples: [Int16] = []
    samples.reserveCapacity(160)
    for byte in f.raw(80) {
        for code in [Int(byte & 0xF), Int(byte >> 4)] {
            let step = steps[index]
            var change = step >> 3
            if code & 4 != 0 { change += step }
            if code & 2 != 0 { change += step >> 1 }
            if code & 1 != 0 { change += step >> 2 }
            predictor = min(max(predictor + (code & 8 != 0 ? -change : change), -32768), 32767)
            index = min(max(index + indexChange[code & 7], 0), 88)
            samples.append(Int16(predictor))
        }
    }
    return Audio(sequence: sequence, samples: samples)
}
