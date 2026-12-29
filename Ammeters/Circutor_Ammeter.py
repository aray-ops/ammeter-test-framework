from Ammeters.base_ammeter import AmmeterEmulatorBase


class CircutorAmmeter(AmmeterEmulatorBase):
    @property
    def get_current_command(self) -> bytes:
        return b"MEASURE_CIRCUTOR -get_measurement -current"

    def measure_current(self) -> float:
        num_samples = 10
        time_step = self.input_value(0.001, 0.01, 0.005)  # Time step (0.001s - 0.01s)
        voltages = [
            self.input_value(0.1, 1.0, 0.5) for _ in range(num_samples)
        ]  # Voltage values

        current = sum(v * time_step for v in voltages)
        return current
