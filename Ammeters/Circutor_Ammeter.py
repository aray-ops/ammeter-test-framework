from Ammeters.base_ammeter import AmmeterEmulatorBase


class CircutorAmmeter(AmmeterEmulatorBase):
    @property
    def get_current_command(self) -> bytes:
        return b"MEASURE_CIRCUTOR -get_measurement -current"

    def measure_current(self) -> float:
        time_step = self.input_value(0.001, 0.01, fixed=0.005)
        voltages = (self.input_value(0.1, 1.0, fixed=0.5) for _ in range(10))
        return sum(voltage * time_step for voltage in voltages)
