import Foundation
import Testing

@testable import SkywatchKit

@MainActor struct ReceiverTests {
    /// Answers each command at once.
    func connected(code: UInt8 = 0, protocolVersion: UInt8 = 1) -> SkywatchReceiver {
        let receiver = SkywatchReceiver()
        receiver.use { [weak receiver] command in
            let answer: [UInt8] =
                command[0] == 0x80
                ? [0x01, 5, protocolVersion, 0, 1, 0, 0x42] : [0x40, 2, command[0], code]
            Task { receiver?.receive(answer) }
        }
        return receiver
    }

    @Test func followsContacts() async throws {
        let receiver = connected()
        try await receiver.begin([.aircraft])
        #expect(receiver.connection == .connected)
        #expect(receiver.hello?.hardwareRevision == "B")

        let now = Date.now
        receiver.receive(vector("aircraft with everything") + vector("drone with everything"), at: now)
        let aircraft = try #require(receiver.aircraft["1090:3C65AC"])
        #expect(aircraft.positionAge(now: now + 3) == 4.2)
        #expect(receiver.drones[7]?.contact.remoteID == "1581F4FEST01")
        receiver.receive(vector("aircraft gone") + vector("drone gone"))
        #expect(receiver.aircraft.isEmpty && receiver.drones.isEmpty)

        // A lost "gone" message does not leave a contact forever.
        receiver.receive(vector("aircraft with everything"), at: now)
        receiver.receive(vector("status"), at: now + 100)
        #expect(receiver.aircraft.isEmpty)
    }

    @Test func handsOverSound() async throws {
        let receiver = connected()
        var samples = 0
        receiver.onAudio = { samples += $0.samples.count }
        receiver.receive(vector("audio"))
        #expect(samples == 160)
    }

    @Test func refusedCommandsThrow() async throws {
        let receiver = connected(code: 3)
        await #expect(throws: SkywatchError.refused(.outOfRange)) { try await receiver.tune(hz: 1) }
        await #expect(throws: SkywatchError.newerProtocol(2)) {
            try await connected(protocolVersion: 2).begin([])
        }
    }

    @Test func disconnectingEndsWaitingCommands() async throws {
        let receiver = SkywatchReceiver()
        await #expect(throws: SkywatchError.notConnected) { try await receiver.voiceOff() }
        receiver.use { _ in }  // never answers
        let command = Task { try await receiver.voiceOff() }
        await Task.yield()
        receiver.disconnect()
        await #expect(throws: SkywatchError.notConnected) { try await command.value }
    }
}
