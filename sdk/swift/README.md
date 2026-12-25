# SkywatchKit

For iOS 17 and macOS 14 or later. In Xcode, add `sdk/swift` as a local package.

```swift
import SkywatchKit
import SwiftUI

struct AircraftList: View {
    @State private var receiver = SkywatchReceiver()

    var body: some View {
        List(receiver.aircraft.values.sorted { $0.contact.id < $1.contact.id }, id: \.contact.id) {
            Text("\($0.contact.callsign ?? $0.contact.address) \($0.contact.baroAltitudeFeet ?? 0) ft")
        }
        .onAppear { receiver.startScan() }
        .onChange(of: receiver.found) { _, found in
            guard receiver.connection == .disconnected, let first = found.first else { return }
            Task { try? await receiver.connect(to: first.id) }
        }
    }
}
```

Voice: `try await receiver.subscribe(to: [.aircraft, .voice, .audio])`, set `receiver.onAudio`, then `try await receiver.tune(hz: 120_500_000)`. Samples are 16-bit at 8000 a second.

Add `NSBluetoothAlwaysUsageDescription` to the app's Info.plist, and the `bluetooth-central` background mode to keep receiving while the phone is locked.
