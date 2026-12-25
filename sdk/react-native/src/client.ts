import {
  type Aircraft,
  type Audio,
  commands,
  decode,
  type Drone,
  type Gain,
  type Hello,
  type Message,
  PROTOCOL_VERSION,
  type ResultCode,
  type Status,
  type Subscription,
  type Voice,
} from './messages.ts';

/** Carries packets between the app and a receiver. */
export interface Connection {
  send(packet: Uint8Array): Promise<void>;
  /** Called once, before anything is sent. */
  listen(onPacket: (packet: Uint8Array) => void, onClose: (error?: Error) => void): void;
  close(): Promise<void>;
}

/** What is known right now. A new object each time something changes. */
export interface Snapshot {
  connected: boolean;
  hello: Hello | null;
  status: Status | null;
  voice: Voice | null;
  aircraft: ReadonlyMap<string, Received<Aircraft>>;
  drones: ReadonlyMap<number, Received<Drone>>;
}

/** receivedAt is Date.now() when the message came. */
export type Received<T> = T & { receivedAt: number };

/** How old a position is now, in seconds. Null if there never was one. */
export function positionAge(contact: Received<Aircraft | Drone>, now = Date.now()): number | null {
  if (contact.positionAgeSeconds === null) return null;
  return contact.positionAgeSeconds + (now - contact.receivedAt) / 1000;
}

export class CommandError extends Error {
  readonly code: ResultCode;
  constructor(code: ResultCode) {
    super(`The receiver refused the command: ${code}`);
    this.name = 'CommandError';
    this.code = code;
  }
}

interface Waiting {
  type: number;
  resolve: (message: Message) => void;
  reject: (error: Error) => void;
  timer: ReturnType<typeof setTimeout>;
}

const ANSWER_MS = 5000;
const FORGET_MS = 90_000;

export class SkywatchClient {
  private state: Snapshot = {
    connected: true,
    hello: null,
    status: null,
    voice: null,
    aircraft: new Map(),
    drones: new Map(),
  };
  private readonly changeListeners = new Set<() => void>();
  private readonly audioListeners = new Set<(audio: Audio) => void>();
  private waiting: Waiting[] = [];
  private changed = false;
  private readonly connection: Connection;

  private constructor(connection: Connection) {
    this.connection = connection;
  }

  /** Say hello and subscribe. Without a subscription, to everything but the sound. */
  static async start(
    connection: Connection,
    subscription: Subscription = { aircraft: true, drones: true, voice: true },
  ): Promise<SkywatchClient> {
    const client = new SkywatchClient(connection);
    connection.listen(
      (packet) => client.receive(packet),
      (error) => client.closed(error),
    );
    try {
      const hello = (await client.ask(commands.getHello(), 0x01)) as Hello;
      if (hello.protocol > PROTOCOL_VERSION)
        throw new Error(`The receiver speaks protocol ${hello.protocol}. Update this app.`);
      await client.subscribe(subscription);
    } catch (error) {
      await client.close();
      throw error;
    }
    return client;
  }

  /** Works with React's useSyncExternalStore. */
  readonly getSnapshot = (): Snapshot => this.state;
  readonly onChange = (listener: () => void): (() => void) => {
    this.changeListeners.add(listener);
    return () => this.changeListeners.delete(listener);
  };
  /** Subscribe with audio: true to get any. */
  onAudio(listener: (audio: Audio) => void): () => void {
    this.audioListeners.add(listener);
    return () => this.audioListeners.delete(listener);
  }

  subscribe = (subscription: Subscription) => this.command(commands.subscribe(subscription));
  /** 118 to 137 MHz. Changes the channel for everyone connected to this receiver. */
  tune = (hz: number) => this.command(commands.tune(hz));
  voiceOff = () => this.command(commands.tune(0));
  /** Up to 16 channels. */
  scan = (hz: number[]) => this.command(commands.scan(hz));
  setSquelch = (snrDb: number) => this.command(commands.setSquelch(snrDb));
  setGain = (gain: Gain) => this.command(commands.setGain(gain));

  async close(): Promise<void> {
    this.closed();
    await this.connection.close();
  }

  private async command(packet: Uint8Array): Promise<void> {
    const answer = await this.ask(packet, 0x40);
    if (answer.type === 'result' && answer.code !== 'ok') throw new CommandError(answer.code);
  }

  /** Resolves with the answer: a Result for this command, or the Hello. */
  private ask(packet: Uint8Array, answerType: number): Promise<Message> {
    if (!this.state.connected) return Promise.reject(new Error('Not connected'));
    return new Promise((resolve, reject) => {
      const fail = (error: Error) => {
        clearTimeout(entry.timer);
        this.waiting = this.waiting.filter((w) => w !== entry);
        reject(error);
      };
      const entry: Waiting = {
        type: answerType === 0x01 ? 0x01 : packet[0]!,
        resolve,
        reject: fail,
        timer: setTimeout(() => fail(new Error('The receiver did not answer')), ANSWER_MS),
      };
      this.waiting.push(entry);
      this.connection.send(packet).catch(fail);
    });
  }

  private answer(type: number, message: Message): void {
    const entry = this.waiting.find((w) => w.type === type);
    if (!entry) return;
    clearTimeout(entry.timer);
    this.waiting = this.waiting.filter((w) => w !== entry);
    entry.resolve(message);
  }

  private receive(packet: Uint8Array): void {
    const next = { ...this.state };
    const receivedAt = Date.now();
    let aircraft: Map<string, Received<Aircraft>> | null = null;
    let drones: Map<number, Received<Drone>> | null = null;
    for (const message of decode(packet)) {
      switch (message.type) {
        case 'hello':
          next.hello = message;
          this.answer(0x01, message);
          break;
        case 'result':
          this.answer(message.command, message);
          break;
        case 'status':
          next.status = message;
          // In case a "gone" message was lost.
          for (const [id, a] of aircraft ?? next.aircraft)
            if (receivedAt - a.receivedAt > FORGET_MS)
              (aircraft ??= new Map(next.aircraft)).delete(id);
          for (const [track, d] of drones ?? next.drones)
            if (receivedAt - d.receivedAt > FORGET_MS)
              (drones ??= new Map(next.drones)).delete(track);
          break;
        case 'voice':
          next.voice = message;
          break;
        case 'aircraft':
          (aircraft ??= new Map(next.aircraft)).set(message.id, { ...message, receivedAt });
          break;
        case 'aircraftGone':
          (aircraft ??= new Map(next.aircraft)).delete(message.id);
          break;
        case 'drone':
          (drones ??= new Map(next.drones)).set(message.track, { ...message, receivedAt });
          break;
        case 'droneGone':
          (drones ??= new Map(next.drones)).delete(message.track);
          break;
        case 'audio':
          this.audioListeners.forEach((listener) => listener(message));
          continue;
      }
      this.changed = true;
    }
    if (!this.changed) return;
    this.changed = false;
    this.state = { ...next, aircraft: aircraft ?? next.aircraft, drones: drones ?? next.drones };
    this.changeListeners.forEach((listener) => listener());
  }

  private closed(error?: Error): void {
    if (!this.state.connected) return;
    this.state = { ...this.state, connected: false };
    [...this.waiting].forEach((w) => w.reject(error ?? new Error('Disconnected')));
    this.changeListeners.forEach((listener) => listener());
  }
}
