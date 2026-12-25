// The receiver's messages. docs/protocol.md describes them. A nil means that the value is not known.

public let protocolVersion = 1

public enum Message: Equatable, Sendable {
    case hello(Hello)
    case status(Status)
    case aircraft(Aircraft)
    case aircraftGone(id: Aircraft.ID)
    case drone(Drone)
    case droneGone(track: Int)
    case audio(Audio)
    case voice(Voice)
    case result(command: UInt8, code: ResultCode)
}

public enum Health: UInt8, Sendable { case off, starting, working, fault }

public struct Hello: Equatable, Sendable {
    public var protocolVersion: Int
    public var firmware: String
    /// "S" for the simulated receiver.
    public var hardwareRevision: String
}

public struct Status: Equatable, Sendable {
    public var uptimeSeconds: Int
    public var aircraft: Health
    public var drones: Health
    public var voice: Health
    /// Since any aircraft was heard. Nil if never.
    public var aircraftQuietSeconds: Int?
    public var dronesQuietSeconds: Int?
    public var aircraftCount: Int
    public var droneCount: Int
    /// Messages this client missed because its link was too slow.
    public var dropped: Int
}

public struct Aircraft: Equatable, Sendable, Identifiable {
    public enum Source: String, Sendable { case mhz1090 = "1090", mhz978 = "978" }

    public struct Flags: OptionSet, Equatable, Sendable {
        public let rawValue: UInt16
        public init(rawValue: UInt16) { self.rawValue = rawValue }
        public static let airborne = Flags(rawValue: 1 << 0)
        public static let directionIsHeading = Flags(rawValue: 1 << 1)
        public static let magneticNorth = Flags(rawValue: 1 << 2)
        public static let ident = Flags(rawValue: 1 << 3)
        public static let alert = Flags(rawValue: 1 << 4)
        public static let tcasAdvisory = Flags(rawValue: 1 << 5)
        public static let military = Flags(rawValue: 1 << 6)
        public static let groundVehicle = Flags(rawValue: 1 << 7)
        public static let rebroadcast = Flags(rawValue: 1 << 8)
        public static let emergency = Flags(rawValue: 1 << 9)
    }

    /// The same for all messages about one contact.
    public var id: String
    public var address: String
    public var source: Source
    public var addressKind: Int
    public var callsign: String?
    public var squawk: String?
    public var category: Int
    public var latitude: Double?
    public var longitude: Double?
    public var baroAltitudeFeet: Int?
    public var gnssAltitudeFeet: Int?
    public var directionDegrees: Int?
    public var speedKnots: Int?
    public var verticalRateFeetPerMinute: Int?
    public var integrity: Int?
    public var signalDbm: Int
    /// When this message was sent. Add the time since it arrived.
    public var seenAgeSeconds: Double?
    public var positionAgeSeconds: Double?
    public var flags: Flags
}

public struct Drone: Equatable, Sendable, Identifiable {
    public enum IDKind: UInt8, Sendable { case none, serial, registration, utm, session }
    public enum Status: UInt8, Sendable {
        case undeclared, ground, airborne, emergency, remoteIdFailure
    }
    public enum OperatorKind: UInt8, Sendable { case takeoff, live, fixed }

    public struct Links: OptionSet, Equatable, Sendable {
        public let rawValue: UInt8
        public init(rawValue: UInt8) { self.rawValue = rawValue }
        public static let bluetooth4 = Links(rawValue: 1 << 0)
        public static let bluetooth5 = Links(rawValue: 1 << 1)
        public static let wifiBeacon = Links(rawValue: 1 << 2)
        public static let wifiNan = Links(rawValue: 1 << 3)
    }

    public var id: Int { track }
    /// The receiver's number for this drone.
    public var track: Int
    /// Text for a serial number or registration, hexadecimal otherwise.
    public var remoteID: String?
    public var idKind: IDKind
    public var craftKind: Int
    public var links: Links
    public var status: Status
    public var latitude: Double?
    public var longitude: Double?
    public var altitudeMeters: Double?
    public var heightMeters: Double?
    /// Otherwise the height is above the takeoff point.
    public var heightAboveGround: Bool
    public var directionDegrees: Int?
    public var speedMetersPerSecond: Double?
    public var verticalSpeedMetersPerSecond: Double?
    public var operatorKind: OperatorKind
    /// Where a person stands. Hide it unless the user asks for it.
    public var operatorLatitude: Double?
    public var operatorLongitude: Double?
    public var operatorAltitudeMeters: Double?
    public var signalDbm: Int
    public var seenAgeSeconds: Double?
    public var positionAgeSeconds: Double?
}

/// 20 ms of sound, 8000 samples a second.
public struct Audio: Equatable, Sendable {
    /// One more each time, wrapping after 65535. A gap means lost sound.
    public var sequence: UInt16
    public var samples: [Int16]
}

public enum Gain: UInt8, Sendable { case auto, high, low }

public struct Voice: Equatable, Sendable {
    public enum State: UInt8, Sendable { case off, quiet, receiving, scanning }
    /// 0 when off.
    public var frequencyHz: Int
    public var state: State
    public var levelDbuv: Int
    public var snrDb: Int
    public var gain: Gain
}

public enum ResultCode: UInt8, Sendable {
    case ok, unknownCommand, badLength, outOfRange, notAllowed
    case unknown = 255
}

public struct Subscription: OptionSet, Sendable {
    public let rawValue: UInt8
    public init(rawValue: UInt8) { self.rawValue = rawValue }
    public static let aircraft = Subscription(rawValue: 1 << 0)
    public static let drones = Subscription(rawValue: 1 << 1)
    public static let voice = Subscription(rawValue: 1 << 2)
    public static let audio = Subscription(rawValue: 1 << 3)
}

public enum Command: Equatable, Sendable {
    case getHello
    case subscribe(Subscription)
    /// 118 to 137 MHz, or 0 for off.
    case tune(hz: UInt32)
    /// 1 to 16 channels.
    case scan(hz: [UInt32])
    case setSquelch(snrDb: UInt8)
    case setGain(Gain)

    public func encoded() -> [UInt8] {
        func words(_ values: [UInt32]) -> [UInt8] {
            values.flatMap { v in (0..<4).map { UInt8(truncatingIfNeeded: v >> (8 * $0)) } }
        }
        let (type, payload): (UInt8, [UInt8]) =
            switch self {
            case .getHello: (0x80, [])
            case .subscribe(let what): (0x81, [what.rawValue])
            case .tune(let hz): (0x82, words([hz]))
            // More than fit is refused by the receiver, so never build a broken message.
            case .scan(let hz): (0x83, [UInt8(min(hz.count, 63))] + words(Array(hz.prefix(63))))
            case .setSquelch(let snrDb): (0x84, [snrDb])
            case .setGain(let gain): (0x85, [gain.rawValue])
            }
        return [type, UInt8(payload.count)] + payload
    }
}
