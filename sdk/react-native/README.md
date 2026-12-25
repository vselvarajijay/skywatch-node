# Skywatch for React Native

Uses [react-native-ble-plx](https://github.com/dotintent/react-native-ble-plx) for Bluetooth, so it needs a development build and does not run in Expo Go. Check that library's own list of supported React Native versions.

```
cd sdk/react-native && npm install      # builds it
cd your-app && npm install react-native-ble-plx ../skywatch-node/sdk/react-native
```

```tsx
import { SkywatchClient, connectWebSocket, positionAge } from '@skywatch/react-native';
import { connectBluetooth, findReceivers } from '@skywatch/react-native/bluetooth';
import { useSyncExternalStore } from 'react';
import { BleManager } from 'react-native-ble-plx';

const manager = new BleManager();
const stop = findReceivers(manager, async (found) => {
  stop();
  const client = await SkywatchClient.start(await connectBluetooth(manager, found.id));
}, console.error);

function AircraftList({ client }: { client: SkywatchClient }) {
  const { aircraft, connected } = useSyncExternalStore(client.onChange, client.getSnapshot);
  if (!connected) return <Text>Receiver lost</Text>;
  return [...aircraft.values()].map((a) => (
    <Text key={a.id}>{a.callsign ?? a.address} {a.baroAltitudeFeet} ft, {positionAge(a)} s ago</Text>
  ));
}
```

Voice: `await client.subscribe({ aircraft: true, voice: true, audio: true })`, then `await client.tune(120_500_000)` and `client.onAudio(({ samples }) => …)`. Samples are 16-bit at 8000 a second. Playing them needs an audio library.

**In a phone simulator**, which has no Bluetooth, start `make simulator` and `uv run --project sdk/python skywatch serve`, then use `connectWebSocket('ws://localhost:7374')` in place of `connectBluetooth`. In the Android emulator the address is `ws://10.0.2.2:7374`, and the debug build has to allow plain connections.

**Permissions.** iOS: `NSBluetoothAlwaysUsageDescription`, and the `bluetooth-central` background mode to keep receiving while locked. Android 12 and later: ask for `BLUETOOTH_SCAN` and `BLUETOOTH_CONNECT` while the app runs; before that, `ACCESS_FINE_LOCATION`. react-native-ble-plx's Expo plugin can add them.
