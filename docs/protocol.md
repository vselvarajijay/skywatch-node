# The receiver's API

A phone talks to the receiver over Bluetooth, a computer over USB. Both carry the same messages.
The SDKs in [`sdk/`](../sdk) handle all of this; read on to write your own client or to change
the protocol. This is version 1.

[`sdk/test-vectors.json`](../sdk/test-vectors.json) holds an example of every message with its
decoded values. The firmware and every SDK are tested against it.

The firmware has not run on a finished board yet, so the protocol has only been tested with the
[simulated receiver](../firmware/README.md#simulated-receiver).

## Bluetooth

The receiver advertises as `Skywatch` and the last four digits of its address, with this service:

| | UUID | Use |
|---|---|---|
| Service | `5B1C0001-7A0E-4C5B-9E0D-3F6B2A9D4E10` | |
| Events | `5B1C0002-7A0E-4C5B-9E0D-3F6B2A9D4E10` | Notify: messages from the receiver |
| Commands | `5B1C0003-7A0E-4C5B-9E0D-3F6B2A9D4E10` | Write: one command each |

- A notification holds one or more whole messages, one after the other.
- Ask for an MTU of at least 100 bytes; 247 is best. iOS does this by itself, Android does not.
  Messages that do not fit wait until the MTU is large enough.
- Up to three phones can connect at once.
- Programming or restarting the drone chip ends every connection, as the phones connect to it.
- There is no pairing. Everything the receiver sends is a public broadcast, but anyone nearby can
  connect and change the channel.

## USB

The receiver shows up as a serial port. The baud rate does not matter. Each message travels in a
frame: the message, its CRC-16/CCITT-FALSE (low byte first), all encoded with
[COBS](https://en.wikipedia.org/wiki/Consistent_Overhead_Byte_Stuffing), then a zero byte. Throw a
frame away if its checksum or length is wrong. The simulated receiver sends the same frames over
TCP.

## Messages

A message is a type byte, a length byte and that many bytes of payload. Numbers are little-endian,
`i` is signed and `u` unsigned.

- Skip types you do not know.
- Ignore extra bytes at the end of a payload. Later versions may add fields there.
- Read a value only if its `known` bit is set. It is 0 otherwise.
- Ages are in tenths of a second. 65535 means never.

After connecting, send `GetHello`, then `Subscribe`. Nothing but answers arrives before that.

### 0x01 Hello

| Field | Type | |
|---|---|---|
| protocol | u8 | 1. Stop if it is higher than you know |
| firmware | 3 × u8 | major, minor, patch |
| hardware revision | u8 | a letter; `S` for the simulated receiver |

### 0x02 Status

Every second, to clients that have subscribed to anything.

| Field | Type | |
|---|---|---|
| uptime | u32 | seconds |
| aircraft, drones, voice | 3 × u8 | 0 off, 1 starting, 2 working, 3 fault |
| aircraft quiet | u16 | seconds since any aircraft was heard; 65535 never |
| drones quiet | u16 | the same for drones |
| aircraft count, drone count | 2 × u16 | contacts in the last minute |
| dropped | u32 | messages this client missed because its link was too slow |

"Working" means that the receiver answers. It cannot tell an empty sky from a broken antenna, so
show the quiet times too.

### 0x10 Aircraft

About once a second for each aircraft.

| Field | Type | |
|---|---|---|
| address | u32 | 24 bits |
| source | u8 | 0 for 1090 MHz, 1 for 978 MHz. An aircraft on both gives two contacts |
| address kind | u8 | 978 MHz only: 0 ICAO, 1 temporary, 2 and 3 relayed by a ground station, 4 vehicle, 5 beacon |
| known | u16 | bits: 0 position, 1 barometric altitude, 2 GNSS altitude, 3 direction, 4 speed, 5 vertical rate, 6 callsign, 7 squawk, 8 integrity |
| flags | u16 | bits: 0 airborne, 1 direction is a heading and not a track, 2 heading from magnetic north, 3 ident, 4 alert, 5 collision advisory, 6 military, 7 ground vehicle, 8 rebroadcast by another station, 9 emergency |
| latitude, longitude | 2 × i32 | 10⁻⁷ degrees |
| barometric altitude | i32 | feet, at standard pressure |
| GNSS altitude | i32 | feet |
| direction | u16 | degrees |
| speed | u16 | knots |
| vertical rate | i16 | feet a minute |
| squawk | u16 | its four digits as a decimal number |
| category | u8 | [emitter category](#emitter-categories), 0 unknown |
| integrity | u8 | navigation integrity category, 0 to 11 |
| signal | i8 | dBm |
| seen age | u16 | since anything was heard from it |
| position age | u16 | since its position changed |
| callsign | 8 bytes | text, filled up with zeros |

The receiver keeps sending an aircraft for a minute after losing it. Show old positions as old: use
the position age, and add the time since the message arrived.

### 0x11 AircraftGone

Not heard for a minute. Address (u32), source (u8), address kind (u8).

### 0x20 Drone

When a drone broadcasts, which is at least once a second.

| Field | Type | |
|---|---|---|
| track | u16 | the receiver's number for this drone, until it restarts |
| ID kind | u8 | 0 none, 1 serial number, 2 registration, 3 traffic management ID, 4 session ID |
| craft kind | u8 | 2 is a helicopter or multirotor; the others are in ASTM F3411 |
| ID | 20 bytes | text for kinds 1 and 2, bytes for 3 and 4 |
| links | u8 | bits: 0 Bluetooth 4, 1 Bluetooth 5, 2 Wi-Fi beacon, 3 Wi-Fi NAN |
| known | u16 | bits: 0 ID, 1 position, 2 altitude, 3 height, 4 speed, 5 direction, 6 vertical speed, 7 operator position, 8 operator altitude, 9 height is above ground and not above the takeoff point |
| status | u8 | 0 undeclared, 1 on the ground, 2 airborne, 3 emergency, 4 Remote ID failure |
| latitude, longitude | 2 × i32 | 10⁻⁷ degrees |
| altitude, height | 2 × i32 | tenths of a metre; the altitude is above the WGS-84 ellipsoid |
| direction | u16 | degrees |
| speed | u16 | cm/s |
| vertical speed | i16 | cm/s |
| operator kind | u8 | what the operator position is: 0 the takeoff point, 1 live, 2 fixed |
| operator latitude, longitude | 2 × i32 | 10⁻⁷ degrees |
| operator altitude | i32 | tenths of a metre |
| signal | i8 | dBm |
| seen age, position age | 2 × u16 | |

Remote ID is not signed. Anyone can broadcast a drone that does not exist.

The operator position is where a person stands. An app should hide it unless the user asks for it.

### 0x21 DroneGone

Not heard for a minute, or found to be the same drone as another track. Track (u16).

### 0x30 Audio

20 ms of sound, only while the squelch is open.

| Field | Type | |
|---|---|---|
| sequence | u16 | one more each time; a gap means lost sound |
| predictor | i16 | decoder state at the start of this block |
| step index | u8 | the same |
| data | 80 bytes | 160 samples at 8 kHz, IMA ADPCM, low half of each byte first |

### 0x31 Voice

When the airband receiver changes, and four times a second while it is on.

| Field | Type | |
|---|---|---|
| frequency | u32 | Hz, 0 when off |
| state | u8 | 0 off, 1 quiet, 2 receiving, 3 scanning |
| level | u8 | dBµV at the receiver chip |
| signal-to-noise | u8 | dB |
| gain | u8 | 1 high, 2 low |

### 0x40 Result

The answer to every command except `GetHello`: the command's type (u8) and a code (u8): 0 done, 1
unknown command, 2 wrong length, 3 value out of range, 4 not allowed here or too busy. For `Tune`
and `Scan`, 0 means that the receiver will do it; the next `Voice` shows that it has.

## Commands

| Type | Name | Payload |
|---|---|---|
| 0x80 | GetHello | none |
| 0x81 | Subscribe | u8, bits: 0 aircraft, 1 drones, 2 voice state, 3 audio. Replaces the last one |
| 0x82 | Tune | u32, Hz, 118,000,000 to 137,000,000. 0 switches the airband receiver off |
| 0x83 | Scan | u8 count, 1 to 16, then a u32 in Hz for each |
| 0x84 | SetSquelch | u8, dB of signal-to-noise, 0 to 60. 0 keeps it open. Starts at 8 |
| 0x85 | SetGain | u8: 0 automatic, 1 high, 2 low |
| 0x86 | ProgramDroneChip | none. USB only: joins the port to the drone chip's bootloader until 10 seconds pass without data |

There is one airband receiver, so `Tune`, `Scan`, `SetSquelch` and `SetGain` change it for every
client.

On an 8.33 kHz channel, tune to the carrier and not to the channel's name: channel 118.005 is on
118.000 MHz.

## Emitter categories

1 light, 2 and 3 medium, 4 high vortex, 5 heavy, 6 high performance, 7 rotorcraft, 9 glider, 10
lighter than air, 11 parachutist, 12 ultralight, 14 drone, 15 space vehicle, 17 and 18 vehicles
on the ground, 19 to 21 obstacles.
