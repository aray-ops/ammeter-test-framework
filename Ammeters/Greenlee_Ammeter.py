from Ammeters.base_ammeter import AmmeterEmulatorBase


class GreenleeAmmeter(AmmeterEmulatorBase):
    @property
    def get_current_command(self) -> bytes:
        return b"MEASURE_GREENLEE -get_measurement"

    def measure_current(self) -> float:
        voltage = self.input_value(1.0, 10.0, 5)  # Random voltage (1V - 10V)
        resistance = self.input_value(0.1, 100.0, 10)  # Random resistance (0.1Ω - 100Ω)
        current = voltage / resistance
        return current
