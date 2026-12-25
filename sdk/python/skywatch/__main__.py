"""Commands for a receiver on USB or a simulated one.

skywatch watch                 print what it hears
skywatch record 120.5 out.wav  record an airband channel
skywatch serve                 pass it on over WebSocket, for apps in a phone simulator
skywatch program-drone-chip    join the USB port to the drone chip's bootloader
"""

import argparse
import asyncio
import json
import struct
import wave
from dataclasses import asdict

import serial
import websockets

from .framing import FrameReader, encode_frame
from .messages import Audio
from .receiver import SIMULATOR, Receiver


def watch(arguments):
    with Receiver(arguments.port) as receiver:
        for message in receiver:
            print(json.dumps({"type": type(message).__name__, **asdict(message)}), flush=True)


def record(arguments):
    with Receiver(arguments.port, audio=True) as receiver, wave.open(arguments.file, "wb") as out:
        out.setparams((1, 2, 8000, 0, "NONE", ""))
        receiver.tune(round(arguments.mhz * 1e6))
        print("Recording while someone talks. Press Ctrl-C to stop.")
        for message in receiver:
            if isinstance(message, Audio):
                out.writeframes(struct.pack(f"<{len(message.samples)}h", *message.samples))


async def bridge(socket, port):
    """One WebSocket packet is one message, without the serial frame."""
    link = serial.serial_for_url(port, timeout=0)
    frames = FrameReader()

    async def outward():
        while True:
            for message in frames.take(link.read(4096)):
                await socket.send(message)
            await asyncio.sleep(0.01)

    task = asyncio.create_task(outward())
    try:
        async for packet in socket:
            if isinstance(packet, bytes):
                link.write(encode_frame(packet))
    finally:
        task.cancel()
        link.close()


async def serve(arguments):
    async with websockets.serve(
        lambda socket: bridge(socket, arguments.port), arguments.host, arguments.listen
    ):
        print(f"ws://{arguments.host}:{arguments.listen}", flush=True)
        await asyncio.Future()


def program_drone_chip(arguments):
    with Receiver(arguments.port) as receiver:
        receiver.program_drone_chip()


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--port", default=SIMULATOR, help="serial port (default: the simulator)")
    actions = parser.add_subparsers(required=True)
    actions.add_parser("watch").set_defaults(run=watch)
    action = actions.add_parser("record")
    action.add_argument("mhz", type=float)
    action.add_argument("file")
    action.set_defaults(run=record)
    action = actions.add_parser("serve")
    action.add_argument("--host", default="127.0.0.1", help="0.0.0.0 to reach it from a phone")
    action.add_argument("--listen", type=int, default=7374)
    action.set_defaults(run=lambda a: asyncio.run(serve(a)))
    actions.add_parser("program-drone-chip").set_defaults(run=program_drone_chip)
    arguments = parser.parse_args()
    try:
        arguments.run(arguments)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
