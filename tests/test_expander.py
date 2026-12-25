import host
import pytest
from expander import ADDRESS, BUTTON, CONFIGURATION_REGISTER, LIGHTS, Expander
from fake_bus import FakeBus
from parts import load_design

_, PARTS = load_design()


def test_lights_are_off_at_power_up_and_when_software_takes_over():
    bus = FakeBus()
    assert bus.lit() == 0
    Expander(bus).start_lights()
    assert bus.lit_history == [0, 0]


def test_takeover_after_a_restart_turns_left_on_lights_off():
    bus = FakeBus()
    first = Expander(bus)
    first.start_lights()
    first.set_light("RADIO", True)
    Expander(bus).start_lights()
    assert bus.lit() == 0


def test_lights_are_independent():
    bus = FakeBus()
    expander = Expander(bus)
    expander.start_lights()
    expander.set_light("ADS-B", True)
    expander.set_light("RADIO", True)
    expander.set_light("ADS-B", False)
    assert bus.lit() == LIGHTS["RADIO"]


def test_button_pin_is_never_driven():
    bus = FakeBus()
    Expander(bus).start_lights()
    assert bus.registers[CONFIGURATION_REGISTER] & BUTTON


def test_pins_match_the_board():
    pin_of = {net: pin for pin, net in PARTS["U2"].pins.items()}
    port_pins = {"1": 1 << 0, "2": 1 << 1, "3": 1 << 2, "5": 1 << 3}  # P0 to P3, datasheet
    assert port_pins[pin_of["BUTTON_N"]] == BUTTON
    assert port_pins[pin_of["ADSB_LIGHT_N"]] == LIGHTS["ADS-B"]
    assert port_pins[pin_of["RADIO_LIGHT_N"]] == LIGHTS["RADIO"]


def test_addresses_do_not_clash():
    assert ADDRESS != 0x76


@pytest.mark.parametrize(
    ("model", "bus"),
    [
        ("Raspberry Pi 5 Model B Rev 1.0", 1),
        ("NVIDIA Jetson Orin Nano Developer Kit", 7),
    ],
)
def test_bus_for_each_host(model, bus):
    assert host.i2c_bus_for(model) == bus


def test_unknown_host_is_an_error():
    with pytest.raises(ValueError, match="--bus"):
        host.i2c_bus_for("Some other computer")
