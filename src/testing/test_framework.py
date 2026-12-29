from dataclasses import asdict
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from uuid import uuid4

from Ammeters.Circutor_Ammeter import CircutorAmmeter
from Ammeters.client import request_current_from_ammeter
from Ammeters.Entes_Ammeter import EntesAmmeter
from Ammeters.Greenlee_Ammeter import GreenleeAmmeter
from src.utils.config import DEFAULT_CONFIG, load_config

from .reporting import archive
from .sampling import sample, summarize

METERS = {
    "greenlee": (GreenleeAmmeter, 0.5),
    "entes": (EntesAmmeter, 50.0),
    "circutor": (CircutorAmmeter, 0.025),
}


class AmmeterTestFramework:
    def __init__(self, config_path: Path | str = DEFAULT_CONFIG):
        self.config = load_config(config_path)
        for name in self.config.ports:
            if name not in METERS:
                raise ValueError(f"Unknown device: {name}")

    def run_test(self, ammeter_type: str) -> dict:
        cfg = self.config
        if ammeter_type not in cfg.ports:
            raise ValueError(f"Device not configured: {ammeter_type}")
        model, expected = METERS[ammeter_type]
        meter = model(cfg.ports[ammeter_type], cfg.reference)
        reference = expected if cfg.reference else None
        command = meter.get_current_command
        with meter.running() as port:
            started = datetime.now(UTC)
            read = partial(request_current_from_ammeter, port, command, cfg.timeout)
            data = sample(read, cfg, reference=reference)

        run = {
            "id": uuid4().hex,
            "device": ammeter_type,
            "started_utc": started.isoformat(),
            "port": port,
            "command": command.decode("ascii"),
            "reference_a": reference,
            "settings": {k: v for k, v in asdict(cfg).items() if k != "directory"},
            **data,
            "summary": summarize(data["samples"], reference),
        }
        archive(run, cfg.directory, cfg.visualization)
        return run
