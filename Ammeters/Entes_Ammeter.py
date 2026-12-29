from Ammeters.base_ammeter import AmmeterEmulatorBase


class EntesAmmeter(AmmeterEmulatorBase):
    @property
    def get_current_command(self) -> bytes:
        return b"MEASURE_ENTES -get_data"

    def measure_current(self) -> float:
        magnetic_field = self.input_value(0.01, 0.1, fixed=0.05)
        calibration_factor = self.input_value(500, 2000, fixed=1000)
        return magnetic_field * calibration_factor
