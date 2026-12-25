import Foundation
import Testing

@testable import SkywatchKit

struct Vector: CustomTestStringConvertible, Sendable {
    let name: String, type: String, message: [UInt8]
    /// Each expected value as text, so that numbers compare whatever their type.
    let expected: [String: String]
    var testDescription: String { name }
}

func bytes(_ hex: String) -> [UInt8] {
    stride(from: 0, to: hex.count, by: 2).map {
        let start = hex.index(hex.startIndex, offsetBy: $0)
        return UInt8(hex[start..<hex.index(start, offsetBy: 2)], radix: 16)!
    }
}

nonisolated(unsafe) private let file: [String: Any] = {  // only read
    let url = URL(filePath: #filePath).appending(path: "../../../../test-vectors.json").standardized
    return try! JSONSerialization.jsonObject(with: Data(contentsOf: url)) as! [String: Any]
}()

let vectors: [Vector] = (file["messages"] as! [[String: Any]]).map {
    Vector(
        name: $0["name"] as! String, type: $0["type"] as! String,
        message: bytes($0["message"] as! String),
        expected: ($0["expected"] as! [String: Any]).mapValues(describe))
}

func vector(_ name: String) -> [UInt8] { vectors.first { $0.name == name }!.message }

func describe(_ value: Any) -> String {
    switch value {
    case is NSNull: "nil"
    case let v as NSNumber where CFGetTypeID(v) == CFBooleanGetTypeID(): String(v.boolValue)
    case let v as NSNumber: String(v.doubleValue)
    case let v as [Any]: v.map(describe).joined(separator: ",")
    default: "\(value)"
    }
}

func show(_ value: (any BinaryInteger)?) -> String { value.map { String(Double($0)) } ?? "nil" }
func show(_ value: Double?) -> String { value.map { String($0) } ?? "nil" }

/// The same names and values as in the file.
func fields(_ message: Message) -> (String, [String: String]) {
    switch message {
    case .hello(let m):
        return ("hello", [
            "protocol": show(m.protocolVersion), "firmware": m.firmware,
            "hardwareRevision": m.hardwareRevision,
        ])
    case .status(let m):
        return ("status", [
            "uptimeSeconds": show(m.uptimeSeconds), "aircraft": "\(m.aircraft)",
            "drones": "\(m.drones)", "voice": "\(m.voice)",
            "aircraftQuietSeconds": show(m.aircraftQuietSeconds),
            "dronesQuietSeconds": show(m.dronesQuietSeconds),
            "aircraftCount": show(m.aircraftCount), "droneCount": show(m.droneCount),
            "dropped": show(m.dropped),
        ])
    case .aircraft(let m):
        let flags: [(Aircraft.Flags, String)] = [
            (.airborne, "airborne"), (.directionIsHeading, "directionIsHeading"),
            (.magneticNorth, "magneticNorth"), (.ident, "ident"), (.alert, "alert"),
            (.tcasAdvisory, "tcasAdvisory"), (.military, "military"),
            (.groundVehicle, "groundVehicle"), (.rebroadcast, "rebroadcast"),
            (.emergency, "emergency"),
        ]
        return ("aircraft", [
            "id": m.id, "address": m.address, "source": m.source.rawValue,
            "addressKind": show(m.addressKind), "callsign": m.callsign ?? "nil",
            "squawk": m.squawk ?? "nil", "category": show(m.category), "latitude": show(m.latitude),
            "longitude": show(m.longitude), "baroAltitudeFeet": show(m.baroAltitudeFeet),
            "gnssAltitudeFeet": show(m.gnssAltitudeFeet),
            "directionDegrees": show(m.directionDegrees), "speedKnots": show(m.speedKnots),
            "verticalRateFeetPerMinute": show(m.verticalRateFeetPerMinute),
            "integrity": show(m.integrity), "signalDbm": show(m.signalDbm),
            "seenAgeSeconds": show(m.seenAgeSeconds),
            "positionAgeSeconds": show(m.positionAgeSeconds),
            "flags": flags.filter { m.flags.contains($0.0) }.map(\.1).joined(separator: ","),
        ])
    case .aircraftGone(let id): return ("aircraftGone", ["id": id])
    case .drone(let m):
        let links: [(Drone.Links, String)] = [
            (.bluetooth4, "bluetooth4"), (.bluetooth5, "bluetooth5"), (.wifiBeacon, "wifiBeacon"),
            (.wifiNan, "wifiNan"),
        ]
        return ("drone", [
            "track": show(m.track), "id": m.remoteID ?? "nil", "idKind": "\(m.idKind)",
            "craftKind": show(m.craftKind),
            "links": links.filter { m.links.contains($0.0) }.map(\.1).joined(separator: ","),
            "status": "\(m.status)", "latitude": show(m.latitude), "longitude": show(m.longitude),
            "altitudeMeters": show(m.altitudeMeters), "heightMeters": show(m.heightMeters),
            "heightAboveGround": "\(m.heightAboveGround)",
            "directionDegrees": show(m.directionDegrees),
            "speedMetersPerSecond": show(m.speedMetersPerSecond),
            "verticalSpeedMetersPerSecond": show(m.verticalSpeedMetersPerSecond),
            "operatorKind": "\(m.operatorKind)", "operatorLatitude": show(m.operatorLatitude),
            "operatorLongitude": show(m.operatorLongitude),
            "operatorAltitudeMeters": show(m.operatorAltitudeMeters),
            "signalDbm": show(m.signalDbm), "seenAgeSeconds": show(m.seenAgeSeconds),
            "positionAgeSeconds": show(m.positionAgeSeconds),
        ])
    case .droneGone(let track): return ("droneGone", ["track": show(track)])
    case .audio(let m):
        return ("audio", [
            "sequence": show(Int(m.sequence)),
            "samples": m.samples.map { show(Int($0)) }.joined(separator: ","),
        ])
    case .voice(let m):
        return ("voice", [
            "frequencyHz": show(m.frequencyHz), "state": "\(m.state)",
            "levelDbuv": show(m.levelDbuv), "snrDb": show(m.snrDb), "gain": "\(m.gain)",
        ])
    case .result(let command, let code):
        return ("result", ["command": show(Int(command)), "code": "\(code)"])
    }
}

@Test(arguments: vectors) func decodes(_ vector: Vector) throws {
    let messages = decode(vector.message)
    try #require(messages.count == 1)
    let (type, values) = fields(messages[0])
    #expect(type == vector.type)
    #expect(values == vector.expected)
}

@Test func buildsTheCommandsTheFirmwareExpects() {
    let commands: [Command] = [
        .getHello, .subscribe([.aircraft, .drones, .voice, .audio]), .tune(hz: 120_500_000),
        .scan(hz: [118_000_000, 121_500_000]), .setSquelch(snrDb: 10), .setGain(.low),
    ]
    let expected = (file["commands"] as! [[String: Any]]).map { bytes($0["message"] as! String) }
    #expect(commands.map { $0.encoded() } == expected)
}

@Test func skipsDamagedAndUnknownMessages() {
    let hello = vector("hello")
    #expect(decode([0x7F, 1, 0] + [0x01, 2, 1, 0] + hello + [0x01, 9, 1]).count == 1)
    for vector in vectors {
        for cut in 0..<vector.message.count { #expect(decode(vector.message.prefix(cut)).isEmpty) }
    }
}
