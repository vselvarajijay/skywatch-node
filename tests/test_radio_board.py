"""Rules the USB radio board's design has to keep, checked on its parts list and layout."""

import re
from pathlib import Path

import airband_block
import layout_radio as layout
import pytest
import radio_budget
from parts import HARDWARE_DIR, load_design

_, PARTS = load_design(HARDWARE_DIR.parent / "radio-board/parts.json")
FIRMWARE = Path(__file__).resolve().parents[1] / "firmware/radio-board"
UNITS = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "k": 1e3, "M": 1e6}

# Nets on the handheld's side of the barrier, and the parts that sit across it.
ISOLATED = {"EAR_A", "EAR_B", "MIC_A", "MIC_B", "MIC_T", "PTT_A", "PTT_B"}
ISOLATED |= {f"J_{signal}_{end}" for signal in ("EAR", "MIC", "PTT") for end in "AB"}
BARRIER_PARTS = {"T1", "T2", "K1"}


def nets(ref):
    return {net for net in PARTS[ref].pins.values() if net}


def value(ref):
    number, unit = re.match(r"([\d.]+)([pnukM]?)", PARTS[ref].value).groups()
    return float(number) * UNITS.get(unit, 1)


def on(net):
    return {ref for ref, part in PARTS.items() if net in part.pins.values()}


def points_along(track, step=0.25):
    for (ax, ay), (bx, by) in zip(track.points, track.points[1:]):
        count = max(1, int(max(abs(bx - ax), abs(by - ay)) / step))
        for i in range(count + 1):
            yield ax + (bx - ax) * i / count, ay + (by - ay) * i / count


def test_every_part_is_placed_on_the_board_and_the_sheet():
    assert set(PARTS) == set(layout.PLACEMENTS) == set(layout.SYMBOL_POSITIONS)


def test_every_net_joins_at_least_two_pins_and_copper_uses_only_these_nets():
    used = [net for part in PARTS.values() for net in part.pins.values() if net]
    assert not {net for net in used if used.count(net) < 2}
    assert {t.net for t in layout.TRACKS} | {v[0] for v in layout.VIAS} <= set(used)


# --- The board cannot transmit ----------------------------------------------


def test_nothing_drives_the_antenna_connectors():
    assert on("ANT") == {"J2", "D4", "L1", "C5", "L2"}
    assert on("ANT2") == {"J3", "D21", "C60"}


def test_the_adsb_modules_other_radio_pins_are_not_connected():
    assert PARTS["U24"].pins["24"] is None  # sub-GHz
    assert PARTS["U24"].pins["35"] is None  # 2.4 GHz


def test_a_limiter_follows_the_first_filter():
    assert PARTS["D5"].pins == {"1": "GND", "2": "GND", "3": "BPF1_OUT"}
    assert "BPF1_OUT" in nets("C8")  # the way into the amplifier


# --- Isolation ---------------------------------------------------------------


def test_only_the_transformers_and_the_relay_cross_the_barrier():
    crossing = {ref for ref in PARTS if nets(ref) & ISOLATED and nets(ref) - ISOLATED}
    assert crossing == BARRIER_PARTS
    assert nets("J6") <= ISOLATED


def test_copper_keeps_its_side_of_the_barrier():
    for track in layout.TRACKS:
        for x, y in points_along(track):
            if track.net in ISOLATED:
                assert x > layout.ISOLATED_LEFT and y < layout.ISOLATED_BOTTOM, track.net
            elif y < layout.ISOLATED_BOTTOM:
                assert x < layout.HOST_RIGHT, track.net
    for net, x, y in layout.VIAS:
        if net in ISOLATED:
            assert x > layout.ISOLATED_LEFT and y < layout.ISOLATED_BOTTOM
        else:
            assert x < layout.HOST_RIGHT or y > layout.ISOLATED_BOTTOM + 1


def test_isolated_parts_are_right_of_the_barrier():
    for ref in PARTS:
        if nets(ref) and nets(ref) <= ISOLATED:
            assert layout.PLACEMENTS[ref].x > layout.ISOLATED_LEFT, ref


def test_no_copper_area_enters_the_isolated_side():
    for corners in [a[1] for a in layout.GROUND_AREAS] + [a[2] for a in layout.POWER_AREAS]:
        for x, y in corners:
            assert x <= layout.HOST_RIGHT or y > layout.ISOLATED_BOTTOM


# --- Push-to-talk ------------------------------------------------------------


def test_push_to_talk_needs_edges_so_a_stuck_pin_opens_it():
    # The microcontroller reaches the circuit only through a capacitor.
    assert on("PTT_TICK") == {"U22", "C78"}
    assert nets("C78") == {"PTT_TICK", "PUMP_AC"}
    assert PARTS["D22"].pins == {"1": "GND", "2": "PUMP", "3": "PUMP_AC"}
    # 10 ms without edges empties it.
    assert value("C79") * value("R61") == pytest.approx(0.01)
    assert nets("R61") == nets("C79") == {"PUMP", "GND"}


def test_relay_lets_go_when_the_pump_is_empty_or_the_timer_has_run_out():
    inverter, gate, timer, relay = (PARTS[ref].pins for ref in ("U26", "U27", "U28", "K1"))
    assert inverter["1"] == "PUMP" and inverter["6"] == "PTT_OFF"
    # NOR: the output is high only when both inputs are low.
    assert "1G02" in PARTS["U27"].mpn
    assert {gate["1"], gate["2"]} == {"PTT_OFF", "PTT_TIMEOUT"} and gate["4"] == "PTT_ON"
    # Q14 of the 74HC4060; its reset pin; the diode that stops it once it has run out.
    assert timer["3"] == "PTT_TIMEOUT" and timer["12"] == "PTT_OFF"
    assert PARTS["D23"].pins == {"1": "OSC_RS", "2": "PTT_TIMEOUT"}
    assert relay["1"] == "PTT_LED_A" and relay["2"] == "GND"
    assert {relay["3"], relay["4"]} == {"PTT_A", "PTT_B"}


def test_the_microcontroller_cannot_drive_the_relay_directly():
    # It can only listen, through 10 kohm, after the cutoff.
    assert "PTT_ON" not in nets("U22") and "PTT_TIMEOUT" not in nets("U22")
    assert value("R66") == value("R67") == 10e3


def test_relay_gets_enough_current():
    # TLP172AM: closes at 3 mA at most, 1.4 V at most across its LED.
    assert 3e-3 < (3.3 * 0.97 - 0.2 - 1.4) / value("R64") < 20e-3


# --- Radio -------------------------------------------------------------------


def test_receiver_reset_straps_choose_i2c_and_are_not_shared():
    # Skyworks AN332, table 15: GPO1 high and GPO2 low when reset is released.
    assert nets("R29") == {"SI_GPO2", "GND"} and on("SI_GPO2") == {"R29", "U7"}
    assert nets("R30") == {"SI_GPO1", "3V3_R"} and on("SI_GPO1") == {"R30", "U7"}


def test_crystal_filter_comes_before_the_if_amplifier():
    order = [name for name, *_ in radio_budget.cascade(radio_budget.RADIO_BOARD)]
    assert (
        order.index("Mixer") < order.index("Crystal filter") < order.index("IF amplifier and pad")
    )
    # From the filter's output, through one match and one capacitor, into the amplifier.
    assert "IFA_IN" in nets("U6") & nets("C20")
    assert nets("L14") | nets("C37") & nets("FL1")


def test_gain_thresholds_in_the_firmware_fit_the_budget():
    text = (FIRMWARE / "radio.h").read_text()
    strong, weak = (int(re.search(rf"RADIO_{n} (\d+)", text)[1]) for n in ("STRONG", "WEAK"))
    high = radio_budget.RADIO_BOARD
    low = radio_budget.low_gain(high)
    limit = min(radio_budget.overload_levels(high).values())
    assert strong <= radio_budget.chip_level(high, limit) - 10
    assert weak <= radio_budget.chip_level(low, strong - radio_budget.chip_level(high, 0)) - 5


def test_antenna_tracks_stay_on_top_over_ground():
    tracks = airband_block.RF_TRACKS + layout.RF_TRACKS
    assert not any(track.bottom for track in tracks)
    assert layout.RF_TRACKS[0].width == airband_block.RF_TRACK


def test_supply_copper_stays_away_from_the_receivers():
    # The airband block starts at AIRBAND_AT; its parts begin about 23 mm below that.
    top = min(layout.PLACEMENTS[ref].y for ref in airband_block.PLACEMENTS)
    for _, _, corners in layout.POWER_AREAS:
        for x, y in corners:
            assert y < top or x > 60


def test_the_block_moves_as_one_piece():
    here, tracks, vias = airband_block.placed_at(0, 0)
    there, moved_tracks, moved_vias = airband_block.placed_at(10, 5)
    for ref, place in here.items():
        assert there[ref].x - place.x == pytest.approx(10)
        assert there[ref].y - place.y == pytest.approx(5)
    assert moved_tracks[0].points[0][0] - tracks[0].points[0][0] == pytest.approx(10)
    assert len(moved_vias) == len(vias)
