import math
from dataclasses import dataclass
from pathlib import Path

import yaml

DEFAULT_CONFIG = Path(__file__).resolve().parents[2] / "config/config.yaml"


@dataclass(frozen=True)
class Settings:
    count: int | None
    duration: float | None
    hz: float
    timeout: float
    reference: bool
    fail_every: int
    ports: dict[str, int]
    directory: Path
    visualization: bool


def positive(value: object) -> bool:
    return type(value) in (float, int) and 0 < value <= 1e9 and math.isfinite(value)


def load_config(path: Path | str = DEFAULT_CONFIG) -> Settings:
    with open(path, encoding="utf-8") as stream:
        doc = yaml.safe_load(stream)
    try:
        test = doc["testing"]
        sampling = test["sampling"]
        output = doc["result_management"]
        cfg = Settings(
            sampling["measurements_count"],
            sampling["total_duration_seconds"],
            sampling["sampling_frequency_hz"],
            test["timeout_seconds"],
            test["reference_mode"],
            test["fail_every"],
            doc["ammeters"],
            Path(output["directory"]),
            output["visualization"],
        )
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Invalid or missing configuration field: {exc}") from exc
    if cfg.count is None and cfg.duration is None:
        raise ValueError("Provide a count or duration")
    if cfg.count is not None and (type(cfg.count) is not int or cfg.count < 1):
        raise ValueError("Count must be a positive integer")
    if cfg.duration is not None and not positive(cfg.duration):
        raise ValueError("Duration must be positive")
    if not positive(cfg.hz) or not positive(cfg.timeout):
        raise ValueError("Frequency and timeout must be positive")
    if type(cfg.fail_every) is not int or cfg.fail_every < 0:
        raise ValueError("fail_every must be a nonnegative integer")
    if type(cfg.reference) is not bool or type(cfg.visualization) is not bool:
        raise ValueError("Expected boolean flags")
    if (
        not isinstance(cfg.ports, dict)
        or not cfg.ports
        or any(type(p) is not int or not 0 <= p <= 65535 for p in cfg.ports.values())
    ):
        raise ValueError("Expected device ports in 0..65535")
    return cfg
