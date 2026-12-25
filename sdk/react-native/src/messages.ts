// The receiver's messages. docs/protocol.md describes them.

export const PROTOCOL_VERSION = 1;

export type Health = 'off' | 'starting' | 'working' | 'fault';

export interface Hello {
  type: 'hello';
  protocol: number;
  firmware: string;
  /** 'S' for the simulated receiver. */
  hardwareRevision: string;
}

export interface Status {
  type: 'status';
  uptimeSeconds: number;
  aircraft: Health;
  drones: Health;
  voice: Health;
  /** Since any aircraft was heard. Null if never. */
  aircraftQuietSeconds: number | null;
  dronesQuietSeconds: number | null;
  aircraftCount: number;
  droneCount: number;
  /** Messages this client missed because its link was too slow. */
  dropped: number;
}

const AIRCRAFT_FLAGS = [
  'airborne',
  'directionIsHeading',
  'magneticNorth',
  'ident',
  'alert',
  'tcasAdvisory',
  'military',
  'groundVehicle',
  'rebroadcast',
  'emergency',
] as const;
export type AircraftFlag = (typeof AIRCRAFT_FLAGS)[number];

/** Null means that the aircraft has not sent the value. */
export interface Aircraft {
  type: 'aircraft';
  /** The same for all messages about one contact. */
  id: string;
  address: string;
  source: '1090' | '978';
  addressKind: number;
  callsign: string | null;
  squawk: string | null;
  category: number;
  latitude: number | null;
  longitude: number | null;
  baroAltitudeFeet: number | null;
  gnssAltitudeFeet: number | null;
  directionDegrees: number | null;
  speedKnots: number | null;
  verticalRateFeetPerMinute: number | null;
  integrity: number | null;
  signalDbm: number;
  /** When this message was sent. Add the time since it arrived. */
  seenAgeSeconds: number | null;
  positionAgeSeconds: number | null;
  flags: AircraftFlag[];
}

export interface AircraftGone {
  type: 'aircraftGone';
  id: string;
}

const ID_KINDS = ['none', 'serial', 'registration', 'utm', 'session'] as const;
const DRONE_LINKS = ['bluetooth4', 'bluetooth5', 'wifiBeacon', 'wifiNan'] as const;
const DRONE_STATUSES = ['undeclared', 'ground', 'airborne', 'emergency', 'remoteIdFailure'] as const;
const OPERATOR_KINDS = ['takeoff', 'live', 'fixed'] as const;

export interface Drone {
  type: 'drone';
  /** The receiver's number for this drone. */
  track: number;
  /** Text for a serial number or registration, hexadecimal otherwise. */
  id: string | null;
  idKind: (typeof ID_KINDS)[number];
  craftKind: number;
  links: (typeof DRONE_LINKS)[number][];
  status: (typeof DRONE_STATUSES)[number];
  latitude: number | null;
  longitude: number | null;
  altitudeMeters: number | null;
  heightMeters: number | null;
  /** Otherwise the height is above the takeoff point. */
  heightAboveGround: boolean;
  directionDegrees: number | null;
  speedMetersPerSecond: number | null;
  verticalSpeedMetersPerSecond: number | null;
  operatorKind: (typeof OPERATOR_KINDS)[number];
  /** Where a person stands. Hide it unless the user asks for it. */
  operatorLatitude: number | null;
  operatorLongitude: number | null;
  operatorAltitudeMeters: number | null;
  signalDbm: number;
  seenAgeSeconds: number | null;
  positionAgeSeconds: number | null;
}

export interface DroneGone {
  type: 'droneGone';
  track: number;
}

/** 20 ms of sound. */
export interface Audio {
  type: 'audio';
  /** One more each time, up to 65535. A gap means lost sound. */
  sequence: number;
  /** 8000 samples a second. */
  samples: Int16Array;
}

const VOICE_STATES = ['off', 'quiet', 'receiving', 'scanning'] as const;
const GAINS = ['auto', 'high', 'low'] as const;
export type Gain = (typeof GAINS)[number];

export interface Voice {
  type: 'voice';
  /** 0 when off. */
  frequencyHz: number;
  state: (typeof VOICE_STATES)[number];
  levelDbuv: number;
  snrDb: number;
  gain: Gain;
}

const RESULT_CODES = ['ok', 'unknownCommand', 'badLength', 'outOfRange', 'notAllowed'] as const;
export type ResultCode = (typeof RESULT_CODES)[number] | 'unknown';

export interface Result {
  type: 'result';
  command: number;
  code: ResultCode;
}

export type Message =
  | Hello
  | Status
  | Aircraft
  | AircraftGone
  | Drone
  | DroneGone
  | Audio
  | Voice
  | Result;

const HEALTH = ['off', 'starting', 'working', 'fault'] as const;

class Fields {
  private at = 0;
  private readonly bytes: Uint8Array;
  private readonly view: DataView;
  constructor(bytes: Uint8Array) {
    this.bytes = bytes;
    this.view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  }
  private next(size: number): number {
    this.at += size;
    return this.at - size; // DataView throws a RangeError past the end
  }
  u8 = () => this.view.getUint8(this.next(1));
  i8 = () => this.view.getInt8(this.next(1));
  u16 = () => this.view.getUint16(this.next(2), true);
  i16 = () => this.view.getInt16(this.next(2), true);
  u32 = () => this.view.getUint32(this.next(4), true);
  i32 = () => this.view.getInt32(this.next(4), true);
  raw(size: number): Uint8Array {
    const start = this.next(size);
    if (this.at > this.bytes.length) throw new RangeError('message too short');
    return this.bytes.subarray(start, this.at);
  }
}

function text(bytes: Uint8Array): string {
  const end = bytes.indexOf(0);
  return String.fromCharCode(...(end < 0 ? bytes : bytes.subarray(0, end))).trim();
}

function hex(bytes: Uint8Array): string {
  return Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
}

function names<T extends string>(all: readonly T[], bits: number): T[] {
  return all.filter((_, i) => bits & (1 << i));
}

/** A later firmware may send values that this version has no name for. */
function name<T extends string>(all: readonly T[], value: number): T {
  return all[value] ?? all[0]!;
}

const tenths = (age: number) => (age === 0xffff ? null : age / 10);
const seconds = (age: number) => (age === 0xffff ? null : age);

function aircraftId(address: number, source: number, kind: number) {
  const hexAddress = address.toString(16).toUpperCase().padStart(6, '0');
  const band = source === 1 ? ('978' as const) : ('1090' as const);
  return { address: hexAddress, source: band, id: [band, ...(kind ? [kind] : []), hexAddress].join(':') };
}

function readAircraft(f: Fields): Aircraft {
  const address = f.u32();
  const source = f.u8();
  const addressKind = f.u8();
  const known = f.u16();
  const flags = names(AIRCRAFT_FLAGS, f.u16());
  const ifKnown = <T>(bit: number, value: T) => (known & (1 << bit) ? value : null);
  return {
    type: 'aircraft',
    ...aircraftId(address, source, addressKind),
    addressKind,
    flags,
    latitude: ifKnown(0, f.i32() / 1e7),
    longitude: ifKnown(0, f.i32() / 1e7),
    baroAltitudeFeet: ifKnown(1, f.i32()),
    gnssAltitudeFeet: ifKnown(2, f.i32()),
    directionDegrees: ifKnown(3, f.u16()),
    speedKnots: ifKnown(4, f.u16()),
    verticalRateFeetPerMinute: ifKnown(5, f.i16()),
    squawk: ifKnown(7, String(f.u16()).padStart(4, '0')),
    category: f.u8(),
    integrity: ifKnown(8, f.u8()),
    signalDbm: f.i8(),
    seenAgeSeconds: tenths(f.u16()),
    positionAgeSeconds: tenths(f.u16()),
    callsign: ifKnown(6, text(f.raw(8))),
  };
}

function readDrone(f: Fields): Drone {
  const track = f.u16();
  const idKind = name(ID_KINDS, f.u8());
  const craftKind = f.u8();
  const id = f.raw(20);
  const links = names(DRONE_LINKS, f.u8());
  const known = f.u16();
  const ifKnown = (bit: number, value: number) => (known & (1 << bit) ? value : null);
  return {
    type: 'drone',
    track,
    id: known & 1 ? (idKind === 'serial' || idKind === 'registration' ? text(id) : hex(id)) : null,
    idKind,
    craftKind,
    links,
    status: name(DRONE_STATUSES, f.u8()),
    latitude: ifKnown(1, f.i32() / 1e7),
    longitude: ifKnown(1, f.i32() / 1e7),
    altitudeMeters: ifKnown(2, f.i32() / 10),
    heightMeters: ifKnown(3, f.i32() / 10),
    heightAboveGround: (known & (1 << 9)) !== 0,
    directionDegrees: ifKnown(5, f.u16()),
    speedMetersPerSecond: ifKnown(4, f.u16() / 100),
    verticalSpeedMetersPerSecond: ifKnown(6, f.i16() / 100),
    operatorKind: name(OPERATOR_KINDS, f.u8()),
    operatorLatitude: ifKnown(7, f.i32() / 1e7),
    operatorLongitude: ifKnown(7, f.i32() / 1e7),
    operatorAltitudeMeters: ifKnown(8, f.i32() / 10),
    signalDbm: f.i8(),
    seenAgeSeconds: tenths(f.u16()),
    positionAgeSeconds: tenths(f.u16()),
  };
}

const STEPS = [
  7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73,
  80, 88, 97, 107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494,
  544, 598, 658, 724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499,
  2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487,
  12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767,
];
const INDEX_CHANGE = [-1, -1, -1, -1, 2, 4, 6, 8];
const clamp = (value: number, low: number, high: number) => Math.min(Math.max(value, low), high);

/** IMA ADPCM. */
function readAudio(f: Fields): Audio {
  const sequence = f.u16();
  let predictor = f.i16();
  let index = Math.min(f.u8(), 88);
  const data = f.raw(80);
  const samples = new Int16Array(160);
  for (let i = 0; i < samples.length; i++) {
    const code = (data[i >> 1]! >> (i % 2 ? 4 : 0)) & 0xf;
    const step = STEPS[index]!;
    let change = step >> 3;
    if (code & 4) change += step;
    if (code & 2) change += step >> 1;
    if (code & 1) change += step >> 2;
    predictor = clamp(predictor + (code & 8 ? -change : change), -32768, 32767);
    index = clamp(index + INDEX_CHANGE[code & 7]!, 0, 88);
    samples[i] = predictor;
  }
  return { type: 'audio', sequence, samples };
}

function read(type: number, f: Fields): Message | null {
  switch (type) {
    case 0x01:
      return {
        type: 'hello',
        protocol: f.u8(),
        firmware: `${f.u8()}.${f.u8()}.${f.u8()}`,
        hardwareRevision: String.fromCharCode(f.u8()),
      };
    case 0x02:
      return {
        type: 'status',
        uptimeSeconds: f.u32(),
        aircraft: name(HEALTH, f.u8()),
        drones: name(HEALTH, f.u8()),
        voice: name(HEALTH, f.u8()),
        aircraftQuietSeconds: seconds(f.u16()),
        dronesQuietSeconds: seconds(f.u16()),
        aircraftCount: f.u16(),
        droneCount: f.u16(),
        dropped: f.u32(),
      };
    case 0x10:
      return readAircraft(f);
    case 0x11:
      return { type: 'aircraftGone', id: aircraftId(f.u32(), f.u8(), f.u8()).id };
    case 0x20:
      return readDrone(f);
    case 0x21:
      return { type: 'droneGone', track: f.u16() };
    case 0x30:
      return readAudio(f);
    case 0x31:
      return {
        type: 'voice',
        frequencyHz: f.u32(),
        state: name(VOICE_STATES, f.u8()),
        levelDbuv: f.u8(),
        snrDb: f.u8(),
        gain: name(GAINS, f.u8()),
      };
    case 0x40:
      return { type: 'result', command: f.u8(), code: RESULT_CODES[f.u8()] ?? 'unknown' };
    default:
      return null; // from a later version
  }
}

/** Read all messages in one packet. Skips what is damaged or unknown. */
export function decode(packet: Uint8Array): Message[] {
  const messages: Message[] = [];
  let at = 0;
  while (at + 2 <= packet.length) {
    const end = at + 2 + packet[at + 1]!;
    if (end > packet.length) break;
    try {
      const message = read(packet[at]!, new Fields(packet.subarray(at + 2, end)));
      if (message) messages.push(message);
    } catch (error) {
      if (!(error instanceof RangeError)) throw error; // too short: skip it
    }
    at = end;
  }
  return messages;
}

export interface Subscription {
  aircraft?: boolean;
  drones?: boolean;
  voice?: boolean;
  audio?: boolean;
}

function command(type: number, bytes: number[] = [], words: number[] = []): Uint8Array {
  const message = new Uint8Array(2 + bytes.length + 4 * words.length);
  message.set([type, message.length - 2, ...bytes]);
  const view = new DataView(message.buffer);
  words.forEach((word, i) => view.setUint32(2 + bytes.length + 4 * i, word, true));
  return message;
}

/** Build a command. Most apps use SkywatchClient instead. */
export const commands = {
  getHello: () => command(0x80),
  subscribe: (s: Subscription) =>
    command(0x81, [
      (s.aircraft ? 1 : 0) | (s.drones ? 2 : 0) | (s.voice ? 4 : 0) | (s.audio ? 8 : 0),
    ]),
  tune: (hz: number) => command(0x82, [], [hz]),
  scan: (hz: number[]) => command(0x83, [hz.length], hz),
  setSquelch: (snrDb: number) => command(0x84, [snrDb]),
  setGain: (gain: Gain) => command(0x85, [GAINS.indexOf(gain)]),
};
