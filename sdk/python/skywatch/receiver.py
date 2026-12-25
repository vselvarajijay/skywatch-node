"""Talk to a receiver on USB, or to a simulated one."""

import collections
import time

import serial

from .framing import FrameReader, encode_frame
from .messages import PROTOCOL_VERSION, Hello, Message, Result, commands, decode

SIMULATOR = "socket://127.0.0.1:7373"
ANSWER_SECONDS = 5


class CommandError(Exception):
    def __init__(self, code):
        super().__init__(f"the receiver refused the command: {code}")
        self.code = code


class Receiver:
    """
    with Receiver("/dev/ttyACM0") as receiver:
        for message in receiver:
            print(message)
    """

    def __init__(self, port: str = SIMULATOR, *, audio: bool = False):
        self.link = serial.serial_for_url(port, timeout=0.1)
        self._frames = FrameReader()
        self._messages: collections.deque[Message] = collections.deque()
        try:
            self.hello = self._ask(commands.get_hello(), lambda m: isinstance(m, Hello))
            if self.hello.protocol > PROTOCOL_VERSION:
                raise RuntimeError(f"the receiver speaks protocol {self.hello.protocol}")
            self.subscribe(aircraft=True, drones=True, voice=True, audio=audio)
        except BaseException:
            self.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        self.link.close()

    def __iter__(self):
        while True:
            if message := self.read():
                yield message

    def read(self, timeout: float | None = None) -> Message | None:
        """Return the next message, or None if none comes in time."""
        end = None if timeout is None else time.monotonic() + timeout
        while not self._messages:
            self._receive()
            if end is not None and time.monotonic() > end and not self._messages:
                return None
        return self._messages.popleft()

    def subscribe(self, **what: bool):
        self._command(commands.subscribe(**what))

    def tune(self, hz: int):
        """118 to 137 MHz. Changes the channel for everyone connected to this receiver."""
        self._command(commands.tune(hz))

    def voice_off(self):
        self._command(commands.tune(0))

    def scan(self, hz: list[int]):
        self._command(commands.scan(hz))

    def set_squelch(self, snr_db: int):
        self._command(commands.set_squelch(snr_db))

    def set_gain(self, gain: str):
        self._command(commands.set_gain(gain))

    def program_drone_chip(self):
        """Afterwards the port belongs to the drone chip's bootloader. Close this receiver."""
        self._command(commands.program_drone_chip())

    def _receive(self) -> list[Message]:
        data = self.link.read(max(1, self.link.in_waiting))
        new = [m for packet in self._frames.take(data) for m in decode(packet)]
        self._messages.extend(new)
        return new

    def _ask(self, command, is_answer):
        self.link.write(b"\0" + encode_frame(command))  # ends anything left on the line
        end = time.monotonic() + ANSWER_SECONDS
        while time.monotonic() < end:
            for message in self._receive():
                if is_answer(message):
                    self._messages.remove(message)
                    return message
        raise TimeoutError("the receiver did not answer")

    def _command(self, command):
        answer = self._ask(command, lambda m: isinstance(m, Result) and m.command == command[0])
        if answer.code != "ok":
            raise CommandError(answer.code)
