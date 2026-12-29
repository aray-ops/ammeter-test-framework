from Ammeters.base_ammeter import AmmeterEmulatorBase


class GreenleeAmmeter(AmmeterEmulatorBase):
    @property
    def get_current_command(self) -> bytes:
        return b"MEASURE_GREENLEE -get_measurement"

    def measure_current(self) -> float:
        voltage = self.input_value(1.0, 10.0, fixed=5)
        resistance = self.input_value(0.1, 100.0, fixed=10)
        return voltage / resistance
