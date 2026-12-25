import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { fromBase64, toBase64 } from '../src/base64.ts';
import { commands, decode } from '../src/messages.ts';

const vectors = JSON.parse(
  readFileSync(new URL('../../test-vectors.json', import.meta.url), 'utf8'),
);
const bytes = (hex: string) => new Uint8Array(Buffer.from(hex, 'hex'));
const plain = (message: object) =>
  JSON.parse(JSON.stringify(message, (_, v) => (v instanceof Int16Array ? [...v] : v)));

for (const { name, type, message, expected } of vectors.messages)
  test(`decodes ${name}`, () => {
    assert.deepEqual(decode(bytes(message)).map(plain), [{ type, ...expected }]);
  });

test('builds the same commands as the firmware expects', () => {
  const built = [
    commands.getHello(),
    commands.subscribe({ aircraft: true, drones: true, voice: true, audio: true }),
    commands.tune(120_500_000),
    commands.scan([118_000_000, 121_500_000]),
    commands.setSquelch(10),
    commands.setGain('low'),
  ];
  assert.deepEqual(
    built.map((b) => Buffer.from(b).toString('hex')),
    vectors.commands.map((c: { message: string }) => c.message),
  );
});

test('reads several messages in one packet, longer ones and unknown ones', () => {
  const [hello, , aircraft] = vectors.messages.map((v: { message: string }) => bytes(v.message));
  const longer = new Uint8Array([hello[0], hello[1] + 1, ...hello.slice(2), 99]);
  const packet = new Uint8Array([0x7f, 2, 1, 2, ...longer, ...aircraft]);
  assert.deepEqual(decode(packet).map((m) => m.type), ['hello', 'aircraft']);
});

test('never throws on damaged packets', () => {
  for (const v of vectors.messages) {
    const good = bytes(v.message);
    for (let cut = 0; cut < good.length; cut++) {
      assert.deepEqual(decode(good.slice(0, cut)), []);
      const wrongLength = good.slice(0, Math.max(cut, 2));
      wrongLength[1] = wrongLength.length - 2;
      if (cut < good.length) assert.ok(decode(wrongLength).length <= 1);
    }
  }
});

test('base64 both ways', () => {
  for (let size = 0; size < 40; size++) {
    const data = Uint8Array.from({ length: size }, (_, i) => (i * 89 + size) & 0xff);
    assert.equal(toBase64(data), Buffer.from(data).toString('base64'));
    assert.deepEqual(fromBase64(toBase64(data)), data);
  }
});
