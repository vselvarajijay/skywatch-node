import json
import random
import re
from dataclasses import asdict
from pathlib import Path

import pytest
from skywatch.framing import FrameReader, decode_frame, encode_frame
from skywatch.messages import commands, decode

VECTORS = json.loads((Path(__file__).parents[2] / "test-vectors.json").read_text())


def snake(name):
    return re.sub("([A-Z])", lambda m: "_" + m[1].lower(), name)


@pytest.mark.parametrize("vector", VECTORS["messages"], ids=lambda v: v["name"])
def test_messages(vector):
    message = bytes.fromhex(vector["message"])
    (decoded,) = decode(message)
    assert snake(type(decoded).__name__).strip("_") == snake(vector["type"])
    expected = {snake(key): value for key, value in vector["expected"].items()}
    assert json.loads(json.dumps(asdict(decoded))) == expected
    assert encode_frame(message).hex() == vector["frame"]


def test_commands():
    built = [
        commands.get_hello(),
        commands.subscribe(aircraft=True, drones=True, voice=True, audio=True),
        commands.tune(120_500_000),
        commands.scan([118_000_000, 121_500_000]),
        commands.set_squelch(10),
        commands.set_gain("low"),
    ]
    assert [b.hex() for b in built] == [c["message"] for c in VECTORS["commands"]]


def test_frames_of_every_length_arrive_in_any_pieces():
    source = random.Random(1)
    reader = FrameReader()
    for length in range(256):
        for values in ([0], [1], range(256)):
            message = bytes((9, length, *source.choices(values, k=length)))
            frame = encode_frame(message)
            cut = source.randrange(len(frame))
            assert reader.take(frame[:cut]) + reader.take(frame[cut:]) == [message]


def test_damage_is_noticed():
    frame = encode_frame(bytes.fromhex(VECTORS["messages"][2]["message"]))[:-1]
    for i in range(len(frame)):
        assert decode_frame(frame[:i] + bytes((frame[i] ^ 0x40,)) + frame[i + 1 :]) is None
        assert decode_frame(frame[:i]) is None


def test_short_and_unknown_messages_are_skipped():
    hello = bytes.fromhex(VECTORS["messages"][0]["message"])
    assert len(decode(b"\x7f\x01\x00" + b"\x01\x02\x01\x00" + hello)) == 1
    for cut in range(len(hello)):
        assert decode(hello[:cut]) == []
