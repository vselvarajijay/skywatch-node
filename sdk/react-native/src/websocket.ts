import type { Connection } from './client.ts';

/**
 * Connect to `skywatch serve` from the Python SDK, which passes on a receiver on USB or a
 * simulated one. For development, in a phone simulator or a browser.
 */
export function connectWebSocket(url: string): Promise<Connection> {
  return new Promise((resolve, reject) => {
    const socket = new WebSocket(url);
    socket.binaryType = 'arraybuffer';
    socket.onerror = () => reject(new Error(`Cannot connect to ${url}`));
    socket.onopen = () =>
      resolve({
        send: async (packet) => socket.send(packet as Uint8Array<ArrayBuffer>),
        listen(onPacket, onClose) {
          socket.onmessage = (event) => onPacket(new Uint8Array(event.data as ArrayBuffer));
          socket.onerror = () => onClose(new Error('The connection failed'));
          socket.onclose = () => onClose();
        },
        close: async () => socket.close(),
      });
  });
}
