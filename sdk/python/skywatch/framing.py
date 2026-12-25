"""Messages on a serial line: COBS with a CRC-16, ended by a zero byte."""

import binascii

MAX_FRAME = 262


def encode_frame(message: bytes) -> bytes:
    data = message + binascii.crc_hqx(message, 0xFFFF).to_bytes(2, "little")
    frame = bytearray()
    for part in data.split(b"\0"):
        while len(part) >= 254:
            frame += b"\xff" + part[:254]
            part = part[254:]
        frame += bytes((len(part) + 1,)) + part
    return bytes(frame) + b"\0"


def decode_frame(frame: bytes) -> bytes | None:
    """Return the message in a frame without its end marker, or None if it is damaged."""
    data = bytearray()
    at = 0
    while at < len(frame):
        run = frame[at]
        part = frame[at + 1 : at + run]
        if run == 0 or len(part) != run - 1:
            return None
        data += part
        at += run
        if run < 255 and at < len(frame):
            data.append(0)
    message = bytes(data[:-2])
    if len(message) < 2 or len(message) != 2 + message[1]:
        return None
    good = binascii.crc_hqx(message, 0xFFFF) == int.from_bytes(data[-2:], "little")
    return message if good else None


class FrameReader:
    def __init__(self):
        self._waiting = b""

    def take(self, data: bytes) -> list[bytes]:
        """Take received bytes and return the whole messages in them."""
        *frames, self._waiting = (self._waiting + data).split(b"\0")
        self._waiting = self._waiting[-MAX_FRAME:]
        return [message for frame in frames if (message := decode_frame(frame))]
