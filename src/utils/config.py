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


def in_range(value: object) -> bool:
    return type(value) in (float, int) and 0 < value <= 1_000_000_000


def load_config(path: Path | str = DEFAULT_CONFIG) -> Settings:
    with open(path, encoding="utf-8") as stream:
        doc = yaml.safe_load(stream)
    try:
        test = doc["testing"]
        sampling = test["sampling"]
        output = doc["result_management"]
        if not isinstance(output["directory"], str) or not output["directory"].strip():
            raise ValueError("result_management.directory cannot be empty")
        cfg = Settings(
            count=sampling["measurements_count"],
            duration=sampling["total_duration_seconds"],
            hz=sampling["sampling_frequency_hz"],
            timeout=test["timeout_seconds"],
            reference=test["reference_mode"],
            fail_every=test["fail_every"],
            ports=doc["ammeters"],
            directory=Path(output["directory"]),
            visualization=output["visualization"],
        )
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Invalid or missing configuration field: {exc}") from exc
    # bool is an int subclass, but true is never a valid count or port.
    if cfg.count is None and cfg.duration is None:
        raise ValueError("Provide a count or duration")
    if cfg.count is not None and (type(cfg.count) is not int or cfg.count < 1):
        raise ValueError("Count must be a positive integer")
    if cfg.duration is not None and not in_range(cfg.duration):
        raise ValueError("Duration must be in (0, 1e9] seconds")
    if not in_range(cfg.hz) or cfg.hz < 1e-9:
        raise ValueError("sampling_frequency_hz must be between 1e-9 and 1e9")
    if not in_range(cfg.timeout):
        raise ValueError("timeout_seconds must be in (0, 1e9]")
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
