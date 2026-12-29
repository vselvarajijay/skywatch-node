"""Rules the design has to keep, checked on parts.json and layout.py without KiCad."""

import re

import airband_block
import layout
import pytest
import radio_budget
import schematic
from parts import load_design

_, PARTS = load_design()
UNITS = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "k": 1e3, "M": 1e6}


def nets(ref):
    return {net for net in PARTS[ref].pins.values() if net}


def on(net):
    return {ref for ref, part in PARTS.items() if net in part.pins.values()}


def value(ref):
    number, unit = re.match(r"([\d.]+)([pnukM]?)", PARTS[ref].value).groups()
    return float(number) * UNITS.get(unit, 1)


def test_every_part_is_placed_on_the_board_and_the_sheet():
    assert layout.PLACEMENTS.keys() == PARTS.keys() == layout.SYMBOL_POSITIONS.keys()


def test_every_net_joins_at_least_two_pins_and_copper_uses_only_these_nets():
    used = [net for part in PARTS.values() for net in part.pins.values() if net]
    assert not {net for net in used if used.count(net) < 2}
    assert {track.net for track in layout.TRACKS} | {via[0] for via in layout.VIAS} <= set(used)


def test_kicad_text_survives_a_round_trip():
    text = '(a "b (c) \\" d" (at 1 -2.5) ())'
    assert schematic.dump(schematic.parse(text)) == text


# --- The board cannot transmit on aviation frequencies -----------------------


def test_nothing_drives_the_antenna_connectors():
    assert on("ANT") == {"J2", "D4", "L1", "C5", "L2"}
    assert on("ANT2") == {"J3", "D21", "FL4"}
    assert on("ANT2_LPF") == {"FL4", "C60"}
    assert on("ANT3") == {"J4", "D22", "J5"}  # Wi-Fi and Bluetooth, by cable to U41


def test_the_amplifiers_point_away_from_the_antennas():
    # PSA4-5043+ datasheet, pad description: pin 3 is the input, pin 1 the output and supply.
    assert PARTS["U4"].pins["3"] == "LNA_IN" and PARTS["U4"].pins["1"] == "LNA_OUT"
    assert PARTS["U46"].pins["3"] == "AMP_IN" and PARTS["U46"].pins["1"] == "AMP_OUT"


def test_only_the_adsb_modules_receive_inputs_are_connected():
    pins = PARTS["U24"].pins
    assert (pins["26"], pins["24"]) == ("ADSB_RF", "UAT_RF")
    assert pins["35"] is None  # 2.4 GHz


# --- Radio -------------------------------------------------------------------


def test_a_limiter_follows_the_first_filter():
    assert PARTS["D5"].pins == {"1": "GND", "2": "GND", "3": "BPF1_OUT"}
    assert "BPF1_OUT" in nets("C8")  # the way into the amplifier


def test_receiver_reset_straps_choose_i2c_and_are_not_shared():
    # Skyworks AN332, table 15: GPO1 high and GPO2 low when reset is released.
    assert nets("R29") == {"SI_GPO2", "GND"} and on("SI_GPO2") == {"R29", "U7"}
    assert nets("R30") == {"SI_GPO1", "3V3_R"} and on("SI_GPO1") == {"R30", "U7"}


def test_crystal_filter_comes_before_the_if_amplifier():
    order = [name for name, *_ in radio_budget.cascade(radio_budget.TYPICAL)]
    assert (
        order.index("Mixer") < order.index("Crystal filter") < order.index("IF amplifier and pad")
    )
    assert "IFA_IN" in nets("U6") & nets("C20")
    assert "XF_IN" in nets("C37") & nets("FL1")


def test_the_receivers_stay_in_reset_until_the_firmware_starts_them():
    for ref, net in {"R14": "RADIO_RST_N", "R43": "ADSB_RST_N", "R98": "C5_EN"}.items():
        assert nets(ref) == {net, "GND"} and value(ref) == 10e3
    assert nets("R42") == {"ADSB_SYNC", "GND"}  # high would start the module's bootloader


def test_antenna_tracks_stay_on_top():
    assert not any(track.bottom for track in airband_block.RF_TRACKS)


def test_the_airband_block_moves_as_one_piece():
    here, tracks, vias = airband_block.placed_at(0, 0)
    there, moved_tracks, moved_vias = airband_block.placed_at(10, 5)
    for ref, place in here.items():
        assert there[ref].x - place.x == pytest.approx(10)
        assert there[ref].y - place.y == pytest.approx(5)
    assert moved_tracks[0].points[0][0] - tracks[0].points[0][0] == pytest.approx(10)
    assert len(moved_vias) == len(vias)
