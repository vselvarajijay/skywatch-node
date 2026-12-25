"""Check Rev C's parts, layout and radio budget against each other, without KiCad.

`make check-board BOARD=rev-c` proves that the KiCad files match the same layout.
"""

import re
from dataclasses import replace

import layout as rev_b
import layout_rev_c as layout
import pytest
import radio_budget
import tower_radio
from expander import RADIO_RESET
from parts import BOARDS, HARDWARE_DIR, load_design

DIRECTORY = HARDWARE_DIR.parent / BOARDS["rev-c"][0]
_, PARTS = load_design(DIRECTORY / "parts.json")
_, REV_B_PARTS = load_design(HARDWARE_DIR.parent / BOARDS["rev-b"][0] / "parts.json")
NETS = {net for part in PARTS.values() for net in part.pins.values() if net}

# Inside edge of the shield frame, from its footprint's position and drawing.
SHIELD = (32, 24, 57, 49)
SIGNAL_PATH = {track.net for track in layout.RF_TRACKS}
CLEAN_SUPPLIES = {"3V3_LNA", "3V3_MIX", "3V3_R", "5V_R", "IFA_BIAS", "IFA_SUPPLY", "GND"}
UNITS = {"p": 1e-12, "n": 1e-9, "u": 1e-6}


def in_shield(x, y):
    left, top, right, bottom = SHIELD
    return left < x < right and top < y < bottom


def points_along(track, step=0.25):
    for (x1, y1), (x2, y2) in zip(track.points, track.points[1:]):
        count = max(1, round(max(abs(x2 - x1), abs(y2 - y1)) / step))
        for i in range(count + 1):
            yield x1 + (x2 - x1) * i / count, y1 + (y2 - y1) * i / count


def value(ref):
    number, unit = re.fullmatch(r"([\d.]+)([pnu])[FH]", PARTS[ref].value).groups()
    return float(number) * UNITS[unit]


def test_every_part_is_placed_on_the_board_and_the_sheet():
    assert layout.PLACEMENTS.keys() == PARTS.keys()
    assert layout.SYMBOL_POSITIONS.keys() == PARTS.keys()


def test_every_net_joins_at_least_two_pins_and_copper_uses_only_these_nets():
    for net in NETS:
        pins = [pin for part in PARTS.values() for pin, name in part.pins.items() if name == net]
        assert len(pins) >= 2, net
    assert {track.net for track in layout.TRACKS} | {net for net, _, _ in layout.VIAS} <= NETS


def test_header_uses_only_power_i2c_and_i2s():
    used = {pin: net for pin, net in PARTS["J1"].pins.items() if net not in (None, "GND")}
    assert used == {
        **{"1": "+3V3", "17": "+3V3", "2": "+5V", "4": "+5V", "3": "SDA", "5": "SCL"},
        **{"12": "I2S_BCLK", "35": "I2S_FS", "38": "I2S_DIN"},
    }


def test_rev_b_circuit_is_carried_over_unchanged():
    changed = {ref for ref, part in REV_B_PARTS.items() if PARTS[ref] != part}
    # A taller socket with more pins used, and the expander's spare pin.
    assert changed == {"J1", "U2"}
    old, new = REV_B_PARTS["U2"], PARTS["U2"]
    assert {pin for pin in old.pins if old.pins[pin] != new.pins[pin]} == {"5"}
    assert new.pins["5"] == "RADIO_RST_N"
    assert RADIO_RESET == 1 << 3


def test_receiver_stays_in_reset_until_software_releases_it():
    assert set(PARTS["R14"].pins.values()) == {"RADIO_RST_N", "GND"}
    assert PARTS["U7"].pins["9"] == "RADIO_RST_N"


def test_receiver_address_pin_selects_the_address_software_uses():
    # Si4732: SENB low is 0x11, high is 0x63.
    assert PARTS["U7"].pins["10"] == "GND"
    assert tower_radio.Receiver.ADDRESS == 0x11


def test_a_test_point_follows_the_filter_lna_mixer_and_if_stage():
    after = {"TP1": "L3", "TP2": "C11", "TP3": "C17", "TP4": "R11"}
    for point, ref in after.items():
        assert PARTS[point].pins["1"] in PARTS[ref].pins.values()


def test_if_amplifier_is_fitted_and_its_bypass_is_not():
    assert not PARTS["R12"].fitted
    assert {PARTS["R12"].pins[pin] for pin in "12"} == {"IF1", "IF2"}
    assert all(PARTS[ref].fitted for ref in ("U6", "C20", "R11"))


def test_signal_path_stays_on_the_top_layer_without_vias():
    assert not any(track.bottom for track in layout.TRACKS if track.net in SIGNAL_PATH)
    assert not [net for net, _, _ in layout.VIAS if net in SIGNAL_PATH]


def test_antenna_track_is_50_ohm():
    _, _, height, permittivity = layout.COPPER_AND_CORE[1]
    impedance = radio_budget.track_impedance(
        layout.RF_TRACK, layout.ZONE_CLEARANCE, height, permittivity
    )
    assert impedance == pytest.approx(50, abs=1)
    widths = {track.width for track in layout.TRACKS if track.net == "ANT"}
    assert widths == {layout.RF_TRACK}


def test_only_the_radio_and_its_supplies_enter_the_shield():
    for track in layout.TRACKS:
        if track.net not in SIGNAL_PATH | CLEAN_SUPPLIES:
            assert not any(in_shield(x, y) for x, y in points_along(track)), track.net


def test_inner_layers_are_ground_only_and_keep_clear_of_the_sensor():
    sensor = rev_b.PLACEMENTS["U1"]
    for layer, corners in layout.GROUND_AREAS:
        if layer != "B.Cu":
            # Outside an area, a line to the right crosses its edge an even number of times.
            crossings = sum(
                (y1 > sensor.y) != (y2 > sensor.y)
                and sensor.x < x1 + (sensor.y - y1) * (x2 - x1) / (y2 - y1)
                for (x1, y1), (x2, y2) in zip(corners, corners[1:] + corners[:1])
                if y1 != y2
            )
            assert crossings % 2 == 0, layer


def test_budget_uses_the_filter_values_that_are_on_the_board():
    design = radio_budget.Bandpass()
    for shunt_coil, shunt_cap, coil, cap in (
        ("L1", "C5", "L2", "C6"),
        ("L3", "C7", "L2", "C6"),
        ("L5", "C12", "L6", "C13"),
        ("L7", "C14", "L6", "C13"),
    ):
        fitted = replace(
            design,
            shunt_henry=value(shunt_coil),
            shunt_farad=value(shunt_cap),
            series_henry=value(coil),
            series_farad=value(cap),
        )
        assert fitted.loss(127.5) == pytest.approx(design.loss(127.5))


def test_budget_meets_its_one_microvolt_goal_with_the_if_amplifier():
    for name, radio in radio_budget.CASES.items():
        microvolts, _, _ = radio_budget.performance(radio)
        assert microvolts < 1, name


def test_budget_assumes_no_less_filter_loss_than_calculated():
    losses = radio_budget.worst_losses(radio_budget.Bandpass(), radio_budget.BAND_MHZ)
    assert max(most for _, most in losses.values()) <= radio_budget.POOR.filter_loss + 0.1


def test_cascade_matches_friis_worked_by_hand():
    # 3 dB of loss before a 20 dB, 1 dB noise amplifier: the losses simply add.
    radio = radio_budget.Radio(
        filter_loss=2.9, lna_gain=20, lna_noise=1, mixer_loss=0, match_loss=0, crystal_loss=0
    )
    name, _, _, gain, noise = radio_budget.cascade(radio)[2]
    assert name == "LNA"
    assert gain == pytest.approx(17)
    assert noise == pytest.approx(4)


def test_overload_distance_matches_free_space_loss_worked_by_hand():
    # 100 m at 127.5 MHz loses 40 + 42.1 - 27.55 = 54.6 dB, so 37 dBm arrives as -17.6 dBm.
    assert radio_budget.overload_distance(-17.6) == pytest.approx(100, rel=0.02)
