"""A stand-in for smbus2.SMBus with a BME280 and a TCA9536 on it."""

from expander import ADDRESS, CONFIGURATION_REGISTER, INPUT_REGISTER, OUTPUT_REGISTER


class FakeBus:
    def __init__(self, sensor_id=0x60, expander=True):
        self.sensor_id = sensor_id
        self.expander = expander
        self.button_down = False
        # Power-up values from the TCA9536 datasheet.
        self.registers = {OUTPUT_REGISTER: 0xFF, CONFIGURATION_REGISTER: 0xFF}
        self.lit_history = []

    def read_byte_data(self, address, register):
        if address == 0x76 and self.sensor_id is not None:
            return {0xD0: self.sensor_id}[register]
        if address == ADDRESS and self.expander:
            if register == INPUT_REGISTER:
                return 0xFE if self.button_down else 0xFF
            return self.registers[register]
        raise OSError(121, "Remote I/O error")

    def write_byte_data(self, address, register, value):
        if address != ADDRESS or not self.expander:
            raise OSError(121, "Remote I/O error")
        assert 0 <= value <= 0xFF
        self.registers[register] = value
        self.lit_history.append(self.lit())

    def lit(self):
        """Pins that are outputs and low. Those are the lights that are on."""
        outputs = ~self.registers[CONFIGURATION_REGISTER]
        return outputs & ~self.registers[OUTPUT_REGISTER] & 0x0F
