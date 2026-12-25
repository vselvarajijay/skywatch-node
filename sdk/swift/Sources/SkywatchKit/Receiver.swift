import CoreBluetooth
import Foundation
import Observation

public enum SkywatchError: Error, Equatable {
    case bluetoothUnavailable
    case notConnected
    case noAnswer
    case refused(ResultCode)
    /// The app is older than the receiver.
    case newerProtocol(Int)
}

/// A contact and when its last message arrived.
public struct Received<Contact: Equatable & Sendable>: Equatable, Sendable {
    public var contact: Contact
    public var at: Date
}

extension Received<Aircraft> {
    /// How old the position is, in seconds. Nil if there never was one.
    public func positionAge(now: Date = .now) -> TimeInterval? {
        contact.positionAgeSeconds.map { $0 + now.timeIntervalSince(at) }
    }
}

extension Received<Drone> {
    /// How old the position is, in seconds. Nil if there never was one.
    public func positionAge(now: Date = .now) -> TimeInterval? {
        contact.positionAgeSeconds.map { $0 + now.timeIntervalSince(at) }
    }
}

/// Finds a receiver over Bluetooth, connects, and keeps what it hears up to date for SwiftUI.
///
/// Add NSBluetoothAlwaysUsageDescription to the app's Info.plist, and the bluetooth-central
/// background mode to keep receiving while the phone is locked.
@MainActor @Observable
public final class SkywatchReceiver: NSObject {
    public struct Found: Identifiable, Equatable, Sendable {
        public let id: UUID
        public var name: String
        public var signalDbm: Int
    }
    public enum Connection: Equatable, Sendable { case disconnected, connecting, connected }

    public private(set) var connection: Connection = .disconnected
    public private(set) var found: [Found] = []
    public private(set) var hello: Hello?
    public private(set) var status: Status?
    public private(set) var voice: Voice?
    public private(set) var aircraft: [Aircraft.ID: Received<Aircraft>] = [:]
    public private(set) var drones: [Drone.ID: Received<Drone>] = [:]

    /// Called with each 20 ms of sound. Subscribe to .audio to get any.
    @ObservationIgnored public var onAudio: ((Audio) -> Void)?

    static let service = CBUUID(string: "5B1C0001-7A0E-4C5B-9E0D-3F6B2A9D4E10")
    static let events = CBUUID(string: "5B1C0002-7A0E-4C5B-9E0D-3F6B2A9D4E10")
    static let commands = CBUUID(string: "5B1C0003-7A0E-4C5B-9E0D-3F6B2A9D4E10")

    private struct Waiting {
        let id = UUID()
        let command: UInt8
        let answer: CheckedContinuation<Message, any Error>
    }
    @ObservationIgnored private var central: CBCentralManager?
    @ObservationIgnored private var peripherals: [UUID: CBPeripheral] = [:]
    @ObservationIgnored private var peripheral: CBPeripheral?
    @ObservationIgnored private var commandCharacteristic: CBCharacteristic?
    @ObservationIgnored private var ready: CheckedContinuation<Void, any Error>?
    @ObservationIgnored private var waiting: [Waiting] = []
    @ObservationIgnored private var scanning = false
    @ObservationIgnored private var write: (([UInt8]) -> Void)?

    public override init() { super.init() }

    /// Fill `found` with the receivers nearby. The first call asks for the Bluetooth permission.
    public func startScan() {
        found = []
        scanning = true
        if central == nil { central = CBCentralManager(delegate: self, queue: .main) }
        scanIfPossible()
    }

    public func stopScan() {
        scanning = false
        if central?.state == .poweredOn { central?.stopScan() }
    }

    /// Connect to one of `found`.
    public func connect(
        to id: Found.ID, subscription: Subscription = [.aircraft, .drones, .voice]
    ) async throws {
        guard let central, central.state == .poweredOn, let peripheral = peripherals[id] else {
            throw SkywatchError.bluetoothUnavailable
        }
        disconnect()
        stopScan()
        connection = .connecting
        self.peripheral = peripheral
        peripheral.delegate = self
        do {
            try await withCheckedThrowingContinuation { ready in
                self.ready = ready
                central.connect(peripheral)
            }
            try await begin(subscription)
        } catch {
            disconnect()
            throw error
        }
    }

    public func disconnect() {
        if let peripheral { central?.cancelPeripheralConnection(peripheral) }
        ended(SkywatchError.notConnected)
    }

    public func subscribe(to what: Subscription) async throws { try await send(.subscribe(what)) }
    /// 118 to 137 MHz. Changes the channel for everyone connected to this receiver.
    public func tune(hz: UInt32) async throws { try await send(.tune(hz: hz)) }
    public func voiceOff() async throws { try await send(.tune(hz: 0)) }
    /// Up to 16 channels.
    public func scan(hz: [UInt32]) async throws { try await send(.scan(hz: hz)) }
    public func setSquelch(snrDb: UInt8) async throws { try await send(.setSquelch(snrDb: snrDb)) }
    public func setGain(_ gain: Gain) async throws { try await send(.setGain(gain)) }

    // MARK: - Messages

    func begin(_ subscription: Subscription) async throws {
        if case .hello(let hello) = try await ask(.getHello), hello.protocolVersion > protocolVersion {
            throw SkywatchError.newerProtocol(hello.protocolVersion)
        }
        try await send(.subscribe(subscription))
        connection = .connected
    }

    /// For tests: talk to something that is not Bluetooth.
    func use(write: @escaping ([UInt8]) -> Void) { self.write = write }

    private func send(_ command: Command) async throws {
        if case .result(_, let code) = try await ask(command), code != .ok {
            throw SkywatchError.refused(code)
        }
    }

    private func ask(_ command: Command) async throws -> Message {
        guard let write else { throw SkywatchError.notConnected }
        let bytes = command.encoded()
        return try await withCheckedThrowingContinuation { answer in
            let entry = Waiting(command: bytes[0], answer: answer)
            waiting.append(entry)
            write(bytes)
            Task { [weak self] in
                try? await Task.sleep(for: .seconds(5))
                self?.giveUp(entry.id)
            }
        }
    }

    private func giveUp(_ id: UUID) {
        guard let index = waiting.firstIndex(where: { $0.id == id }) else { return }
        waiting.remove(at: index).answer.resume(throwing: SkywatchError.noAnswer)
    }

    private func answer(_ command: UInt8, _ message: Message) {
        guard let index = waiting.firstIndex(where: { $0.command == command }) else { return }
        waiting.remove(at: index).answer.resume(returning: message)
    }

    func receive(_ packet: some Collection<UInt8>, at now: Date = .now) {
        for message in decode(packet) {
            switch message {
            case .hello(let value):
                hello = value
                answer(0x80, message)
            case .result(let command, _): answer(command, message)
            case .status(let value):
                status = value
                // In case a "gone" message was lost.
                aircraft = aircraft.filter { now.timeIntervalSince($1.at) < 90 }
                drones = drones.filter { now.timeIntervalSince($1.at) < 90 }
            case .voice(let value): voice = value
            case .aircraft(let value): aircraft[value.id] = Received(contact: value, at: now)
            case .aircraftGone(let id): aircraft[id] = nil
            case .drone(let value): drones[value.id] = Received(contact: value, at: now)
            case .droneGone(let track): drones[track] = nil
            case .audio(let value): onAudio?(value)
            }
        }
    }

    private func ended(_ error: any Error) {
        connection = .disconnected
        peripheral = nil
        commandCharacteristic = nil
        write = nil
        ready?.resume(throwing: error)
        ready = nil
        let unanswered = waiting
        waiting = []
        for entry in unanswered { entry.answer.resume(throwing: error) }
        hello = nil
        status = nil
        voice = nil
        aircraft = [:]
        drones = [:]
    }

    private func scanIfPossible() {
        guard scanning, central?.state == .poweredOn else { return }
        central?.scanForPeripherals(withServices: [Self.service])
    }
}

// Core Bluetooth calls these on the main queue, as asked for in startScan().
extension SkywatchReceiver: @preconcurrency CBCentralManagerDelegate {
    public func centralManagerDidUpdateState(_ central: CBCentralManager) {
        if central.state == .poweredOn {
            scanIfPossible()
        } else {
            ended(SkywatchError.bluetoothUnavailable)
        }
    }

    public func centralManager(
        _ central: CBCentralManager, didDiscover peripheral: CBPeripheral,
        advertisementData: [String: Any], rssi: NSNumber
    ) {
        peripherals[peripheral.identifier] = peripheral
        let name = advertisementData[CBAdvertisementDataLocalNameKey] as? String ?? peripheral.name
        let new = Found(
            id: peripheral.identifier, name: name ?? "Skywatch", signalDbm: rssi.intValue)
        if let index = found.firstIndex(where: { $0.id == new.id }) {
            found[index] = new
        } else {
            found.append(new)
        }
    }

    public func centralManager(_ central: CBCentralManager, didConnect peripheral: CBPeripheral) {
        peripheral.discoverServices([Self.service])
    }

    public func centralManager(
        _ central: CBCentralManager, didFailToConnect peripheral: CBPeripheral, error: (any Error)?
    ) {
        if peripheral == self.peripheral { ended(error ?? SkywatchError.notConnected) }
    }

    public func centralManager(
        _ central: CBCentralManager, didDisconnectPeripheral peripheral: CBPeripheral,
        error: (any Error)?
    ) {
        if peripheral == self.peripheral { ended(error ?? SkywatchError.notConnected) }
    }
}

extension SkywatchReceiver: @preconcurrency CBPeripheralDelegate {
    public func peripheral(_ peripheral: CBPeripheral, didDiscoverServices error: (any Error)?) {
        guard let service = peripheral.services?.first(where: { $0.uuid == Self.service }) else {
            return ended(error ?? SkywatchError.notConnected)
        }
        peripheral.discoverCharacteristics([Self.events, Self.commands], for: service)
    }

    public func peripheral(
        _ peripheral: CBPeripheral, didDiscoverCharacteristicsFor service: CBService,
        error: (any Error)?
    ) {
        let characteristics = service.characteristics ?? []
        guard let events = characteristics.first(where: { $0.uuid == Self.events }),
            let commands = characteristics.first(where: { $0.uuid == Self.commands })
        else { return ended(error ?? SkywatchError.notConnected) }
        commandCharacteristic = commands
        peripheral.setNotifyValue(true, for: events)
    }

    public func peripheral(
        _ peripheral: CBPeripheral, didUpdateNotificationStateFor characteristic: CBCharacteristic,
        error: (any Error)?
    ) {
        guard characteristic.isNotifying, let commands = commandCharacteristic else {
            return ended(error ?? SkywatchError.notConnected)
        }
        write = { peripheral.writeValue(Data($0), for: commands, type: .withResponse) }
        ready?.resume()
        ready = nil
    }

    public func peripheral(
        _ peripheral: CBPeripheral, didUpdateValueFor characteristic: CBCharacteristic,
        error: (any Error)?
    ) {
        if let value = characteristic.value { receive(value) }
    }
}
