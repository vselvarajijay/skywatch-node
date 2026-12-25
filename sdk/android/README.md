# Skywatch for Android

For Android 8 (API 26) and later. Add it to your app's `settings.gradle.kts`:

```kotlin
include(":skywatch")
project(":skywatch").projectDir = file("../skywatch-node/sdk/android")
```

and `implementation(project(":skywatch"))` to the app.

```kotlin
val found = findReceivers(context).first()
val client = SkywatchClient.start(connectBluetooth(context, found.device))

client.state.collect { state ->
    for ((aircraft, at) in state.aircraft.values) println("${aircraft.callsign} ${aircraft.baroAltitudeFeet} ft")
}
```

Voice: `client.subscribe(setOf(Subscription.AIRCRAFT, Subscription.AUDIO))`, collect `client.audio`, then `client.tune(120_500_000)`. Samples are 16-bit at 8000 a second, ready for `AudioTrack`.

The library's manifest lists the Bluetooth permissions. Your app has to ask the user for them while it runs: `BLUETOOTH_SCAN` and `BLUETOOTH_CONNECT` on Android 12 and later, `ACCESS_FINE_LOCATION` before that.
