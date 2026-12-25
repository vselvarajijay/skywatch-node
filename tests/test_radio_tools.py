"""The USB radio board's software on the computer, with a stand-in for the board."""

import io
import os
import pty
from pathlib import Path

import noise_test
import pytest
import radio_board


@pytest.mark.parametrize("text", ("118", "118.3", "121.500", "137.000"))
def test_accepts_airband_frequencies(text):
    assert radio_board.frequency(text) == text


@pytest.mark.parametrize("text", ("117.975", "137.001", "118.0001", "1183", "x", "-118", ""))
def test_refuses_other_frequencies(text):
    with pytest.raises(radio_board.argparse.ArgumentTypeError):
        radio_board.frequency(text)


def test_sync_line_becomes_a_time_on_this_computers_clock():
    line = "sync us=2000000 now=2003000 frames=96000 dropped=48"
    point = radio_board.sync_point(1000.5, line)
    assert point == {"time": 1000.497, "frame": 96000, "dropped": 48}


def test_audio_frame_time_follows_the_sync_points_even_across_lost_audio():
    points = [
        {"time": 10.0, "frame": 0, "dropped": 0},
        {"time": 11.0, "frame": 48000, "dropped": 0},
        {"time": 13.0, "frame": 96000, "dropped": 48000},
    ]
    assert radio_board.frame_time(points, 24000) == pytest.approx(10.5)
    assert radio_board.frame_time(points, 48000) == pytest.approx(11.0)
    assert radio_board.frame_time(points, 96000) == pytest.approx(13.0)
    assert radio_board.frame_time(points, 144000) == pytest.approx(15.0)


def beast(kind, body):
    return b"\x1a" + bytes([kind]) + body.replace(b"\x1a", b"\x1a\x1a")


def test_beast_messages_survive_any_split_and_escaped_bytes():
    clock, level, message = (0x1A2B3C4D1A5F).to_bytes(6), b"\x1a", bytes(range(0x10, 0x1E))
    stream = b"junk" + beast(0x33, clock + level + message) + beast(0x32, bytes(7) + message[:7])
    expected = [(0x1A2B3C4D1A5F, 0x1A, message), (0, 0, message[:7])]
    assert radio_board.BeastSplitter().feed(stream) == expected
    splitter = radio_board.BeastSplitter()
    assert [m for byte in stream for m in splitter.feed(bytes([byte]))] == expected


def test_a_cut_short_beast_message_does_not_hide_the_next():
    good = beast(0x32, bytes(range(1, 15)))
    assert len(radio_board.BeastSplitter().feed(beast(0x33, b"\x01\x02") + good)) == 1


class NeverAsked:
    def ask(self, *_):
        raise AssertionError("the tool tried to key the radio")

    send = ask


def test_talk_refuses_to_run_without_a_terminal():
    with pytest.raises(SystemExit):
        radio_board.talk(NeverAsked(), keys=io.StringIO("\n"))


@pytest.mark.parametrize("typed", (b"q\n", b"\x04", b"yes\n"))
def test_talk_starts_only_on_a_bare_enter(typed):
    main, terminal = pty.openpty()
    os.write(main, typed)
    with open(terminal) as keys:
        radio_board.talk(NeverAsked(), keys=keys)
    os.close(main)


def result(receiver="board", **changes):
    levels = {str(khz): 12 for khz in noise_test.CHANNELS_KHZ}
    return {"receiver": receiver, "levels": levels | changes}


def test_comparison_passes_when_nothing_changes():
    rows, bad, passed = noise_test.compare(result(), result())
    assert passed and not bad and len(rows) == 3


def test_a_spur_near_125_mhz_fails():
    _, bad, passed = noise_test.compare(result(), result(**{"125000": 19}))
    assert not passed and bad == [125000]


def test_a_general_rise_fails():
    louder = {str(khz): 16 for khz in noise_test.CHANNELS_KHZ}
    rows, _, passed = noise_test.compare(result(), result(**louder))
    assert not passed and [row[3] for row in rows] == [False, True, True]


def test_results_from_different_receivers_cannot_be_compared():
    with pytest.raises(ValueError):
        noise_test.compare(result(), result("rtl-sdr"))


def test_rtl_power_output_is_reduced_to_one_level_per_channel():
    bins = 1522
    row = "2026-12-24, 10:00:00, 118000000, 137025000, 12500.00, 10, "
    first = row + ", ".join(["-50"] * bins)
    second = row + ", ".join(["-40"] * bins)
    levels = noise_test.read_rtl_power(first + "\n" + second + "\n")
    assert set(levels) == set(noise_test.CHANNELS_KHZ)
    assert set(levels.values()) == {-45}


def test_limits_match_the_test_plan():
    plan = (Path(__file__).resolve().parents[1] / "docs/radio-board-test-plan.md").read_text()
    assert f"| Median of all channels | {noise_test.MEDIAN_LIMIT} dB |" in plan
    share = f"{noise_test.BAD_CHANNELS_LIMIT:.0%}".replace("%", " %")
    assert (
        f"| Channels that rise more than {noise_test.CHANNEL_LIMIT} dB | {share} of them |" in plan
    )
    assert f"124.9 to 125.1 MHz | {noise_test.GUARD_LIMIT} dB |" in plan
    assert f"{len(noise_test.CHANNELS_KHZ)} channels" in plan
