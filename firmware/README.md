# Firmware

C++ on ESP-IDF 5.5.7, for the board's two chips.

> **Never run on this board**, as no board exists yet. Both programs compile. The shared code is tested on a computer with stand-ins for the hardware. Everything that touches real chips, in `main/` and `drone/`, is untested. Times and levels marked "estimate" in the code need setting on hardware.

| Folder | |
|---|---|
| `core/` | Everything that does not need the hardware: reading the aircraft module and Remote ID, contacts, channel control, sound, and the messages to apps |
| `main/` | ESP32-S3: USB, the airband receiver's chips, lights and button |
| `drone/` | ESP32-C5: listens to Wi-Fi and Bluetooth, passes on what looks like Remote ID, and connects to phones |
| `host/` | Tests of `core/`, and the simulated receiver |

## How it works

- **Aircraft.** The main chip sets up the ADSBee module, checks every reply, and restarts it after 5 seconds of silence.
- **Drones.** The drone chip switches between Wi-Fi channels, mostly 6, 44 and 149, and scans Bluetooth in between, so it can miss single broadcasts. A drone heard in several ways becomes one contact once its ID is known. The drone chip is restarted after 5 seconds of silence.
- **Voice.** Sound is sent only while the squelch is open. Gain drops by itself near a strong transmitter. A scan stops on a voice and waits 3 seconds for an answer.
- **Phones.** They connect to the drone chip, because two radios at 2.4 GHz would drown each other out. The main chip keeps every phone's queue and sends a packet only when the drone chip has room for it. Restarting or flashing the drone chip disconnects the phones. The radio takes turns, so drones may be missed while phones are served. That is not measured yet.
- **Slow links.** Each app has its own queue. Voice goes first. What does not fit is dropped and counted in the status message.
- **Failure.** The status message says every second which receivers answer and when each last heard anything. A task that hangs restarts the chip.

| Light | |
|---|---|
| 1 | On. Blinks if a receiver has a fault. |
| 2 | A phone is connected |
| 3 | An aircraft was heard in the last second |
| 4 | A drone was heard in the last second |

The button switches the lights off and on.

## Simulated receiver

`make simulator` runs `core/` on your computer with made-up aircraft around San Francisco, two drones, and a tone in place of a voice for 4 seconds out of 10. It accepts four apps on TCP port 7373. For other places: `build/host/skywatch-sim 7373 51.47 -0.45`.

An app in a phone simulator cannot use Bluetooth. `uv run --project sdk/python skywatch serve` passes the simulated receiver on over WebSocket, which the React Native SDK can use. With `--port` it does the same for a real one on USB.

## Build and flash

```
make check-firmware
make firmware
make flash-main PORT=/dev/ttyACM0
make flash-drone PORT=/dev/ttyACM0
```

The drone chip has no USB port of its own. `flash-drone` asks the main chip to join it to the USB port, so flash the main chip first. For a blank main chip, hold BOOT while plugging in the cable. Flashing is untested.

## Sources

[ADSBee m1421 datasheet](https://pantsforbirds.com/product/adsbee-m1421/) of 2026-12-14, ASTM F3411 as implemented by [opendroneid-core-c](https://github.com/opendroneid/opendroneid-core-c) (Apache-2.0, used only in the tests), Skyworks AN332 and AN619.
