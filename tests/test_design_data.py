"""Check parts.json and layout.py against each other, without KiCad."""

import layout
import schematic
from parts import load_design

_, PARTS = load_design()
NETS = {net for part in PARTS.values() for net in part.pins.values() if net}


def test_every_part_is_placed_on_the_board_and_the_sheet():
    assert layout.PLACEMENTS.keys() == PARTS.keys()
    assert layout.SYMBOL_POSITIONS.keys() == PARTS.keys()


def test_only_the_socket_is_on_the_bottom():
    assert [ref for ref, place in layout.PLACEMENTS.items() if place.bottom] == ["J1"]


def test_copper_only_uses_nets_from_the_parts_file():
    used = {track.net for track in layout.TRACKS} | {net for net, _, _ in layout.VIAS}
    assert used <= NETS


def test_every_net_joins_at_least_two_pins():
    for net in NETS:
        pins = [pin for part in PARTS.values() for pin, name in part.pins.items() if name == net]
        assert len(pins) >= 2, net


def test_header_power_pins():
    pins = PARTS["J1"].pins
    assert [pins[pin] for pin in ("2", "4")] == [None, None]  # 5V, not used
    assert [pins[pin] for pin in ("1", "17")] == ["+3V3", "+3V3"]
    grounds = ("6", "9", "14", "20", "25", "30", "34", "39")
    assert {pins[pin] for pin in grounds} == {"GND"}


def test_header_carries_only_power_and_i2c():
    used = {pin: net for pin, net in PARTS["J1"].pins.items() if net not in (None, "GND")}
    assert used == {"1": "+3V3", "17": "+3V3", "3": "SDA", "5": "SCL"}


def test_expander_lights_are_off_while_its_pins_float_high():
    # From 3.3 V through a resistor and the light into the expander, so no
    # current flows until the expander pulls the pin low.
    for resistor, light in (("R2", "D2"), ("R3", "D3")):
        assert PARTS[resistor].pins["1"] == "+3V3"
        assert PARTS[resistor].pins["2"] == PARTS[light].pins["2"]  # anode
        assert PARTS[light].pins["1"] in PARTS["U2"].pins.values()  # cathode


def test_kicad_text_survives_a_round_trip():
    text = '(a "b (c) \\" d" (at 1 -2.5) ())'
    assert schematic.dump(schematic.parse(text)) == text
