import type { BleManager, Device } from 'react-native-ble-plx';

import { fromBase64, toBase64 } from './base64.ts';
import type { Connection } from './client.ts';

export const SERVICE = '5b1c0001-7a0e-4c5b-9e0d-3f6b2a9d4e10';
export const EVENTS = '5b1c0002-7a0e-4c5b-9e0d-3f6b2a9d4e10';
export const COMMANDS = '5b1c0003-7a0e-4c5b-9e0d-3f6b2a9d4e10';

/**
 * Look for receivers nearby. Returns a function that stops the search. Ask for the Bluetooth
 * permissions first.
 */
export function findReceivers(
  manager: BleManager,
  onFound: (receiver: { id: string; name: string; signalDbm: number | null }) => void,
  onError: (error: Error) => void,
): () => void {
  void manager.startDeviceScan([SERVICE], null, (error, device) => {
    if (error) onError(error);
    else if (device)
      onFound({ id: device.id, name: device.name ?? 'Skywatch', signalDbm: device.rssi });
  });
  return () => void manager.stopDeviceScan();
}

/** Connect to a receiver that findReceivers found. */
export async function connectBluetooth(manager: BleManager, id: string): Promise<Connection> {
  // iOS picks the MTU itself and ignores this.
  let device: Device = await manager.connectToDevice(id, { requestMTU: 247 });
  try {
    device = await device.discoverAllServicesAndCharacteristics();
  } catch (error) {
    await manager.cancelDeviceConnection(id).catch(() => {});
    throw error;
  }
  return {
    async send(packet) {
      await device.writeCharacteristicWithResponseForService(SERVICE, COMMANDS, toBase64(packet));
    },
    listen(onPacket, onClose) {
      device.onDisconnected((error) => onClose(error ?? undefined));
      device.monitorCharacteristicForService(SERVICE, EVENTS, (error, characteristic) => {
        if (error) onClose(error);
        else if (characteristic?.value) onPacket(fromBase64(characteristic.value));
      });
    },
    async close() {
      await manager.cancelDeviceConnection(id).catch(() => {}); // already gone
    },
  };
}
