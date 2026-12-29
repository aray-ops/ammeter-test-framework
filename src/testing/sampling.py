import time
from collections.abc import Callable
from math import isclose
from statistics import fmean, median, stdev

from src.utils.config import Settings


def sample(
    read: Callable[[], float],
    cfg: Settings,
    *,
    reference: float | None = None,
    clock: Callable[[], float] = time.perf_counter,
    sleep: Callable[[float], None] = time.sleep,
) -> dict:
    """Schedule reads from the start time so slow reads do not shift later ones."""
    rows = []
    slot = 0
    start = clock()
    while cfg.count is None or len(rows) < cfg.count:
        target = slot / cfg.hz
        if cfg.duration is not None and target >= cfg.duration:
            break
        remaining = target - (clock() - start)
        if remaining > 0:
            sleep(remaining)
        now = clock() - start
        if cfg.duration is not None and now >= cfg.duration:
            # Count scheduled starts strictly before the deadline.
            slot = int(cfg.duration * cfg.hz)
            if slot / cfg.hz < cfg.duration:
                slot += 1
            break
        slot = max(slot, int(now * cfg.hz))
        row = {
            "scheduled_s": slot / cfg.hz,
            "started_s": now,
            "current_a": None,
            "error": None,
        }
        try:
            if cfg.fail_every and (len(rows) + 1) % cfg.fail_every == 0:
                raise TimeoutError("Simulated timeout")
            value = read()
            row["current_a"] = value
            if reference is not None and not isclose(value, reference, rel_tol=1e-9):
                row["error"] = (
                    f"Reference mismatch: expected {reference} A, got {value} A"
                )
        except (OSError, ValueError) as exc:
            row["error"] = f"{type(exc).__name__}: {exc}"
        row["latency_s"] = clock() - start - now
        rows.append(row)
        slot += 1
    return {
        "elapsed_s": clock() - start,
        "missed_slots": slot - len(rows),
        "samples": rows,
    }


def summarize(rows: list[dict], reference: float | None) -> dict:
    readings = [r for r in rows if r["current_a"] is not None]
    values = [r["current_a"] for r in readings if not r.get("error")]
    mean = fmean(values) if values else None
    sd = stdev(values) if len(values) > 1 else None
    mape = None
    if reference and readings:
        # Include mismatches so failed checks do not hide the size of the error.
        errors = (abs(r["current_a"] - reference) / abs(reference) for r in readings)
        mape = 100 * fmean(errors)

    return {
        "attempts": len(rows),
        "valid": len(values),
        "success_pct": 100 * len(values) / len(rows) if rows else None,
        "mean_a": mean,
        "median_a": median(values) if values else None,
        "stdev_a": sd,
        "min_a": min(values, default=None),
        "max_a": max(values, default=None),
        "cv_pct": 100 * sd / abs(mean) if mean and sd is not None else None,
        "max_lateness_ms": max(
            (1000 * (r["started_s"] - r["scheduled_s"]) for r in rows), default=None
        ),
        "mean_latency_ms": 1000 * fmean(r["latency_s"] for r in rows) if rows else None,
        "mape_pct": mape,
    }
