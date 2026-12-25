import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { CommandError, type Connection, positionAge, SkywatchClient } from '../src/index.ts';

const vectors = JSON.parse(
  readFileSync(new URL('../../test-vectors.json', import.meta.url), 'utf8'),
);
const vector = (name: string) =>
  new Uint8Array(
    Buffer.from(vectors.messages.find((v: { name: string }) => v.name === name).message, 'hex'),
  );

/** Answers commands at once, with `code`. */
class FakeReceiver implements Connection {
  code = 0;
  protocol = 1;
  sent: number[] = [];
  packet: (packet: Uint8Array) => void = () => {};
  drop: (error?: Error) => void = () => {};
  listen(onPacket: typeof this.packet, onClose: typeof this.drop) {
    this.packet = onPacket;
    this.drop = onClose;
  }
  async send(packet: Uint8Array) {
    this.sent.push(packet[0]!);
    const answer =
      packet[0] === 0x80 ? [1, 5, this.protocol, 0, 1, 0, 0x42] : [0x40, 2, packet[0]!, this.code];
    queueMicrotask(() => this.packet(new Uint8Array(answer)));
  }
  async close() {}
}

test('starts, follows contacts and tells listeners', async () => {
  const receiver = new FakeReceiver();
  const client = await SkywatchClient.start(receiver);
  assert.deepEqual(receiver.sent, [0x80, 0x81]);
  assert.equal(client.getSnapshot().hello?.hardwareRevision, 'B');

  let changes = 0;
  client.onChange(() => changes++);
  const before = client.getSnapshot();
  receiver.packet(vector('aircraft with everything'));
  assert.equal(changes, 1);
  assert.notEqual(client.getSnapshot(), before); // React needs a new object
  assert.equal(before.aircraft.size, 0);
  const aircraft = client.getSnapshot().aircraft.get('1090:3C65AC')!;
  assert.equal(aircraft.callsign, 'DLH456');
  assert.equal(positionAge(aircraft, aircraft.receivedAt + 3000), 4.2);
  receiver.packet(vector('aircraft gone'));
  assert.equal(client.getSnapshot().aircraft.size, 0);

  receiver.packet(vector('drone with everything'));
  assert.equal(client.getSnapshot().drones.get(7)?.id, '1581F4FEST01');
  receiver.packet(vector('drone gone'));
  assert.equal(client.getSnapshot().drones.size, 0);
  await client.close();
});

test('hands over sound without a change', async () => {
  const receiver = new FakeReceiver();
  const client = await SkywatchClient.start(receiver, { audio: true });
  let samples = 0;
  client.onAudio((audio) => (samples += audio.samples.length));
  const before = client.getSnapshot();
  receiver.packet(vector('audio'));
  assert.equal(samples, 160);
  assert.equal(client.getSnapshot(), before);
  await client.close();
});

test('a refused command and a lost connection both reject', async () => {
  const receiver = new FakeReceiver();
  const client = await SkywatchClient.start(receiver);
  receiver.code = 3;
  await assert.rejects(client.tune(1), (e) => e instanceof CommandError && e.code === 'outOfRange');
  receiver.send = async () => {}; // no answer
  const pending = client.tune(120_500_000);
  receiver.drop(new Error('out of range'));
  await assert.rejects(pending, /out of range/);
  assert.equal(client.getSnapshot().connected, false);
  await assert.rejects(client.voiceOff(), /Not connected/);
});

test('refuses a receiver with a newer protocol', async () => {
  const receiver = new FakeReceiver();
  receiver.protocol = 2;
  await assert.rejects(SkywatchClient.start(receiver), /Update this app/);
});
