from Ammeters.base_ammeter import AmmeterEmulatorBase


class EntesAmmeter(AmmeterEmulatorBase):
    @property
    def get_current_command(self) -> bytes:
        return b"MEASURE_ENTES -get_data"

    def measure_current(self) -> float:
        magnetic_field = self.input_value(
            0.01, 0.1, 0.05
        )  # Magnetic field strength (0.01T - 0.1T)
        calibration_factor = self.input_value(
            500, 2000, 1000
        )  # Calibration factor (500 - 2000)
        current = magnetic_field * calibration_factor
        return current
