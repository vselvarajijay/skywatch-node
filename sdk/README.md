# SDKs

Four libraries for the same receiver. Pick the one for your app:

| | For | Connects over |
|---|---|---|
| [`react-native`](react-native) | iOS and Android apps in TypeScript | Bluetooth, WebSocket |
| [`swift`](swift) | iOS and Mac apps | Bluetooth |
| [`android`](android) | Android apps in Kotlin | Bluetooth |
| [`python`](python) | Computers | USB, simulated receiver |

All read the messages in [`docs/protocol.md`](../docs/protocol.md), use the same names for the same things, and are tested against [`test-vectors.json`](test-vectors.json), which the firmware's own code writes. `None`, `null` or `nil` means that a value is not known.

None is published to a package registry yet. **The Bluetooth parts have never talked to a receiver**, as no board exists. They compile, and everything above them is tested.

## In your app

- Show the age of each position, and let old ones fade. Every SDK has a function that gives the age now.
- Show when the link or a receiver has stopped. An empty map must not look like an empty sky.
- Keep the position of a drone's operator hidden unless the user asks for it.
- Do not offer it for navigation or for keeping aircraft apart.
