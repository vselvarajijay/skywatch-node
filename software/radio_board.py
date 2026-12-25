#!/usr/bin/env python3
"""Use the USB radio board: record tower audio with ADS-B, key a handheld radio, load firmware.

    python3 radio_board.py status
    python3 radio_board.py record 118.300 --seconds 60 --output session
    python3 radio_board.py talk
    python3 radio_board.py flash radio_board.uf2

Needs only Python and arecord on Linux. Not yet run on real hardware.
"""

import argparse
import contextlib
import json
import os
import select
import shutil
import signal
import subprocess
import sys
import termios
import threading
import time
import tty
from pathlib import Path

SERIAL_FOLDER = Path("/dev/serial/by-id")
CONTROL, ADSB = "if03", "if05"  # USB interface numbers, from firmware/radio-board
AUDIO_DEVICE = "hw:CARD=Radio"
RATE = 48_000
HOLD_SECONDS = 0.1  # the firmware lets go after 0.3
BOOT_DISK = Path("/dev/disk/by-label/RPI-RP2")


def find_port(interface, folder=SERIAL_FOLDER):
    ports = sorted(folder.glob(f"usb-Skywatch_Skywatch_Radio_*-{interface}"))
    if len(ports) != 1:
        raise SystemExit(f"found {len(ports)} radio boards, expected one")
    return ports[0]


def open_port(path):
    port = os.open(path, os.O_RDWR | os.O_NOCTTY)
    tty.setraw(port)
    termios.tcflush(port, termios.TCIOFLUSH)
    return port


class Lines:
    """Whole lines from a serial port, each with the time it arrived."""

    def __init__(self, port):
        self.port, self.buffer = port, b""

    def read(self, timeout):
        """Return (host time, line), or None after the timeout."""
        deadline = time.monotonic() + timeout
        while b"\n" not in self.buffer:
            left = deadline - time.monotonic()
            if left <= 0 or not select.select([self.port], [], [], left)[0]:
                return None
            data = os.read(self.port, 4096)
            if not data:
                raise ConnectionError("the radio board was unplugged")
            self.buffer += data
        line, self.buffer = self.buffer.split(b"\n", 1)
        return time.time(), line.decode("ascii", "replace").strip()


def fields(line):
    """Read "ok measure khz=118300 level=20" into a dictionary."""
    return dict(word.split("=", 1) for word in line.split() if "=" in word)


class Board:
    def __init__(self, port):
        self.port, self.lines = port, Lines(port)

    def send(self, command):
        os.write(self.port, command.encode() + b"\n")

    def ask(self, command, timeout=3):
        """Send a command and return its reply's fields. Periodic sync lines are skipped."""
        self.send(command)
        deadline = time.monotonic() + timeout
        while (left := deadline - time.monotonic()) > 0:
            answer = self.lines.read(left)
            if answer and answer[1].startswith("ok"):
                return fields(answer[1])
            if answer and answer[1].startswith("error"):
                raise RuntimeError(f"the board refused: {command}")
        raise TimeoutError(f"no reply to: {command}")


def frequency(text):
    """Accept MHz with at most three decimals, inside the airband."""
    whole, _, decimals = text.partition(".")
    if not (whole.isdecimal() and len(whole) == 3 and len(decimals) <= 3):
        raise argparse.ArgumentTypeError("use MHz, such as 118.300")
    if decimals and not decimals.isdecimal():
        raise argparse.ArgumentTypeError("use MHz, such as 118.300")
    if not 118_000 <= int(whole) * 1000 + int(decimals.ljust(3, "0")) <= 137_000:
        raise argparse.ArgumentTypeError("use 118 to 137 MHz")
    return text


# --- Recording ---------------------------------------------------------------


def sync_point(arrived, line):
    """Turn a sync line into {host time, audio frame, frames lost so far}.

    The board says how long before sending the line it took that frame. The time the line spent
    on USB is not known, so the result can be late by a few milliseconds.
    """
    values = {name: int(value) for name, value in fields(line).items()}
    return {
        "time": round(arrived - (values["now"] - values["us"]) / 1e6, 6),
        "frame": values["frames"],
        "dropped": values["dropped"],
    }


def frame_time(points, frame):
    """The host time of an audio frame, from the sync points around it."""
    if len(points) < 2:
        raise ValueError("needs two sync points")
    after = next((i for i, p in enumerate(points) if p["frame"] > frame), len(points) - 1)
    a, b = points[max(after, 1) - 1], points[max(after, 1)]
    if a["frame"] == b["frame"]:
        return b["time"]
    share = (frame - a["frame"]) / (b["frame"] - a["frame"])
    return a["time"] + share * (b["time"] - a["time"])


class BeastSplitter:
    """Cut a Beast stream into messages. 0x1A starts one; inside one it is sent twice."""

    LENGTHS = {0x31: 2, 0x32: 7, 0x33: 14}  # message bytes, after 6 of clock and 1 of level

    def __init__(self):
        self.data = b""

    def feed(self, data):
        self.data += data
        messages = []
        while True:
            start = self.data.find(b"\x1a")
            if start < 0:
                self.data = b""
                return messages
            self.data = self.data[start:]
            if len(self.data) < 2:
                return messages
            length = self.LENGTHS.get(self.data[1])
            if length is None:
                self.data = self.data[2 if self.data[1] == 0x1A else 1 :]
                continue
            body, at = bytearray(), 2
            while len(body) < length + 7 and at < len(self.data):
                if self.data[at] == 0x1A:
                    if at + 1 == len(self.data):
                        return messages  # its second half has not arrived
                    if self.data[at + 1] != 0x1A:
                        break  # cut short: the next message starts here
                    at += 1
                body.append(self.data[at])
                at += 1
            if len(body) == length + 7:
                messages.append((int.from_bytes(body[:6]), body[6], bytes(body[7:])))
            elif at >= len(self.data):
                return messages
            self.data = self.data[at:]


def record_adsb(port, path, stop):
    """Write one JSON line per message: arrival time, module clock, level and message."""
    splitter = BeastSplitter()
    with path.open("w") as log:
        while not stop.is_set():
            if not select.select([port], [], [], 0.2)[0]:
                continue
            arrived = time.time()
            for clock, level, message in splitter.feed(os.read(port, 4096)):
                row = {"time": round(arrived, 6), "clock": clock, "level": level}
                log.write(json.dumps(row | {"message": message.hex()}) + "\n")


def record(board, adsb_port, channel, seconds, folder, gain="auto"):
    """Write tower.wav, adsb.jsonl and session.json. Both logs use this computer's clock."""
    folder.mkdir(parents=True)
    board.ask(f"gain {gain}")
    board.ask(f"tune {channel}")
    stop, points = threading.Event(), []
    listener = threading.Thread(target=record_adsb, args=(adsb_port, folder / "adsb.jsonl", stop))
    listener.start()
    command = ["arecord", "-q", "-D", AUDIO_DEVICE, "-f", "S16_LE", "-r", str(RATE), "-c", "2"]
    recorder = subprocess.Popen([*command, str(folder / "tower.wav")])
    try:
        end = time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0:
            if recorder.poll() is not None:
                raise RuntimeError("arecord stopped")
            answer = board.lines.read(min(left, 0.5))
            if answer and answer[1].startswith("sync"):
                points.append(sync_point(*answer))
    finally:
        recorder.send_signal(signal.SIGINT)
        recorder.wait()
        stop.set()
        listener.join()
        board.ask("off")
        session = {"channel_mhz": channel, "rate": RATE, "channels": ["tower", "handheld"]}
        (folder / "session.json").write_text(json.dumps(session | {"sync": points}, indent=2))
    return points


# --- Handheld radio ----------------------------------------------------------


def talk(board, keys=sys.stdin):
    """Close the push-to-talk contact while a person at the keyboard says so.

    One Enter starts one transmission, the next Enter ends it. There is no option to start one
    from a script, and it refuses input that is not a terminal.
    """
    if not keys.isatty():
        raise SystemExit("talk needs a person at a terminal")
    print("TEST WITH AN LED OR A METER ONLY. Do not connect a radio.")
    while True:
        print("Enter: start talking. q and Enter: quit.")
        if keys.readline() != "\n":  # anything else, and the end of input, never keys
            return
        token = board.ask("ptt arm")["token"]
        started = time.monotonic()
        print("TALKING. Enter: stop.")
        try:
            while not select.select([keys], [], [], HOLD_SECONDS)[0]:
                board.send(f"ptt hold {token}")
                answer = board.lines.read(0)
                if answer and answer[1].startswith("error"):
                    print("The board ended the transmission.")
                    break
            else:
                keys.readline()
        finally:
            board.send("ptt release")
        print(f"Stopped after {time.monotonic() - started:.1f} s.")
        time.sleep(1.1)  # the hardware timer needs a pause
        termios.tcflush(board.port, termios.TCIFLUSH)
        board.lines.buffer = b""


# --- Firmware ----------------------------------------------------------------


def flash(image, disk=BOOT_DISK):
    """Restart the board as a USB disk and copy the firmware to it."""
    if not disk.exists():
        port = open_port(find_port(CONTROL))
        os.write(port, b"bootsel\n")
        os.close(port)
    deadline = time.monotonic() + 10
    while not disk.exists():
        if time.monotonic() > deadline:
            raise SystemExit("the board did not restart. Hold BOOT while you plug it in.")
        time.sleep(0.2)
    subprocess.run(["udisksctl", "mount", "-b", str(disk)], check=False, capture_output=True)
    mounts = subprocess.run(
        ["findmnt", "-n", "-o", "TARGET", str(disk.resolve())],
        check=True,
        capture_output=True,
        text=True,
    )
    shutil.copy(image, mounts.stdout.strip())
    os.sync()
    print("Firmware copied. The board restarts by itself.")


@contextlib.contextmanager
def opened(interface):
    port = open_port(find_port(interface))
    try:
        yield port
    finally:
        os.close(port)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="show what the board is doing")
    recording = commands.add_parser("record", help="record tower audio and ADS-B together")
    recording.add_argument("frequency", type=frequency, help="MHz")
    recording.add_argument("--seconds", type=float, default=60)
    recording.add_argument("--output", type=Path, required=True, help="a new folder")
    recording.add_argument("--gain", choices=("auto", "high", "low"), default="auto")
    commands.add_parser("talk", help="key a handheld radio by hand")
    commands.add_parser("flash", help="load firmware").add_argument("image", type=Path)
    args = parser.parse_args()

    if args.command == "flash":
        return flash(args.image)
    with opened(CONTROL) as control:
        board = Board(control)
        if args.command == "status":
            board.send("status")
            while answer := board.lines.read(0.5):
                print(answer[1])
        elif args.command == "talk":
            talk(board)
        else:
            with opened(ADSB) as adsb:
                points = record(board, adsb, args.frequency, args.seconds, args.output, args.gain)
            print(f"{args.output}: {len(points)} sync points")


if __name__ == "__main__":
    main()
