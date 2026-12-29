import time
from collections.abc import Callable
from math import ceil
from statistics import fmean, median, stdev

from src.utils.config import Settings


def sample(
    read: Callable[[], float],
    cfg: Settings,
    *,
    clock: Callable[[], float] = time.perf_counter,
    sleep: Callable[[float], None] = time.sleep,
) -> dict:
    """Anchor slots to one monotonic start. Skip expired slots after slow reads."""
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
            # The last read or sleep crossed the deadline before the next slot.
            slot = ceil(cfg.duration * cfg.hz)
            # A decimal boundary such as 0.07 * 100 can round just above 7.
            if (slot - 1) / cfg.hz >= cfg.duration:
                slot -= 1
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
            row["current_a"] = read()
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
    values = [r["current_a"] for r in rows if r["current_a"] is not None]
    mean = fmean(values) if values else None
    sd = stdev(values) if len(values) > 1 else None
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
        "mape_pct": 100 * fmean(abs(v - reference) / abs(reference) for v in values)
        if reference and values
        else None,
    }
