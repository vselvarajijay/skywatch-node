"""The SDK against the real firmware code, running in the simulated receiver."""

import os
import socket
import subprocess
import time

import pytest
from skywatch import Aircraft, Audio, CommandError, Drone, Receiver, Status, Voice

SIMULATOR = os.environ.get("SKYWATCH_SIM")
pytestmark = pytest.mark.skipif(
    not SIMULATOR, reason="set SKYWATCH_SIM to the skywatch-sim program"
)


@pytest.fixture(scope="module")
def port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        number = s.getsockname()[1]
    process = subprocess.Popen([SIMULATOR, str(number)], stdout=subprocess.PIPE)
    process.stdout.readline()
    yield f"socket://127.0.0.1:{number}"
    assert process.poll() is None, "the simulator crashed"
    process.kill()


def collect(receiver, seconds, enough=lambda messages: False):
    messages = []
    end = time.monotonic() + seconds
    while time.monotonic() < end and not enough(messages):
        if message := receiver.read(0.2):
            messages.append(message)
    return messages


def of(kind, messages):
    return [m for m in messages if isinstance(m, kind)]


def test_everything_arrives(port):
    with Receiver(port, audio=True) as receiver:
        assert receiver.hello.hardware_revision == "S"
        with pytest.raises(CommandError, match="outOfRange"):
            receiver.tune(100_000_000)
        receiver.tune(120_500_000)
        messages = collect(
            receiver,
            20,
            lambda ms: len({a.id for a in of(Aircraft, ms)}) == 8
            and len(of(Audio, ms)) > 100
            and any(s.aircraft == "working" for s in of(Status, ms)),
        )
        receiver.voice_off()

    aircraft = {a.id: a for a in of(Aircraft, messages)}
    assert len(aircraft) == 8
    assert {a.source for a in aircraft.values()} == {"978", "1090"}
    assert all(a.latitude and a.position_age_seconds == 0 for a in aircraft.values())
    assert {d.id for d in of(Drone, messages)} == {"SIMULATEDDRONE1", "SIMULATEDDRONE2"}
    assert any(v.state == "receiving" for v in of(Voice, messages))
    status = of(Status, messages)[-1]
    assert (status.aircraft, status.drones, status.voice) == ("working", "working", "working")
    assert status.dropped == 0

    # Nothing was lost on the way, and it sounds like something.
    audio = of(Audio, messages)
    assert [a.sequence for a in audio] == list(range(audio[0].sequence, audio[-1].sequence + 1))
    assert max(max(a.samples) for a in audio) > 5000


def test_two_clients_at_once(port):
    with Receiver(port) as one, Receiver(port) as two:
        one.scan([118_000_000, 121_500_000])
        for receiver in (one, two):
            assert any(v.frequency_hz for v in of(Voice, collect(receiver, 2)))
