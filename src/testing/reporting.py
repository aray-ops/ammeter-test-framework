import json
import logging
from contextlib import suppress
from html import escape
from pathlib import Path

SUMMARY_FIELDS = (
    "mean_a",
    "median_a",
    "stdev_a",
    "min_a",
    "max_a",
    "cv_pct",
    "success_pct",
    "mape_pct",
)


def fmt(value: float | None) -> str:
    return "-" if value is None else f"{value:.6g}"


def load_run(path: Path) -> dict:
    """Validate the fields used by the comparison table."""
    try:
        run = json.loads(path.read_text(encoding="utf-8"))
        for key in ("id", "device", "started_utc"):
            if not isinstance(run[key], str) or not run[key]:
                raise ValueError(f"Invalid {key}")
        stats = run["summary"]
        if type(stats["valid"]) is not int or type(stats["attempts"]) is not int:
            raise ValueError("Invalid sample counts")
        if not 0 <= stats["valid"] <= stats["attempts"]:
            raise ValueError("Inconsistent sample counts")
        for key in SUMMARY_FIELDS:
            if stats[key] is not None and type(stats[key]) not in (int, float):
                raise ValueError(f"Invalid {key}")
        return run
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"Invalid run file {path}: {exc}") from exc


def comparison(runs: list[dict]) -> str:
    lines = [
        "device     run      valid/total "
        + " ".join(f"{f:>11}" for f in SUMMARY_FIELDS)
    ]
    for run in runs:
        stats = run["summary"]
        ratio = f"{stats['valid']}/{stats['attempts']}"
        lines.append(
            f"{run['device']:<10} {run['id'][:8]} {ratio:<11} "
            + " ".join(f"{fmt(stats[f]):>11}" for f in SUMMARY_FIELDS)
        )
    return "\n".join(lines)


def report(run: dict) -> str:
    rows = run["samples"]
    stats = run["summary"]
    low, high = stats["min_a"], stats["max_a"]
    end = max(run["elapsed_s"], 1e-9)

    def y(v: float) -> float:
        return 125 if high == low else 220 - 190 * (v - low) / (high - low)

    marks = []
    if stats["mean_a"] is not None:
        height = y(stats["mean_a"])
        marks.append(
            f'<path d="M90 {height} H870" stroke="#0e806f" stroke-dasharray="5 4"/>'
        )
    for row in rows:
        v = None if row["error"] else row["current_a"]
        x = 90 + 780 * row["started_s"] / end
        color = "#bc3926" if v is None else "#1653a0"
        title = escape(row["error"] or f"{fmt(v)} A")
        marks.append(
            f'<circle cx="{x}" cy="{240 if v is None else y(v)}" r="4" fill="{color}"><title>{row["started_s"]:.6f}s / {title}</title></circle>'
        )
    details = "".join(
        f"<tr><td>{k}</td><td>{fmt(v)}</td></tr>" for k, v in stats.items()
    )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>Ammeter run</title>
<style>body{{font:16px system-ui;color:#152d46;max-width:900px;margin:4% auto;padding:1rem}}
td{{padding:.35rem 1rem;border-bottom:1px solid #dde6ed}}td+td{{text-align:right}}</style>
<h1>{run["device"].upper()} / current (A)</h1><p>{run["started_utc"]} · {run["id"]}</p>
<p>Blue points show readings. The dashed line marks the mean. Red points indicate errors.</p>
<svg viewBox="0 0 900 280" width="100%" role="img" aria-label="Current versus elapsed seconds">
<path d="M90 20 V250 H875" stroke="#899bad" fill="none"/>
<text x="0" y="30">{fmt(high)}</text><text x="0" y="222">{fmt(low)}</text>
<text x="90" y="273">0 s</text><text x="790" y="273">{end:.3f} s</text>
{"".join(marks)}</svg><table>{details}</table></html>"""


def archive(run: dict, root: Path, visualize: bool) -> None:
    folder = root / run["id"]
    folder.mkdir(parents=True)
    temp = folder / "run.tmp"
    temp.write_text(json.dumps(run, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temp.replace(folder / "run.json")

    if visualize:
        html = folder / "report.tmp"
        try:
            html.write_text(report(run), encoding="utf-8")
            html.replace(folder / "report.html")
        except Exception as exc:
            with suppress(OSError):
                html.unlink(missing_ok=True)
            logging.getLogger(__name__).warning(
                "Could not create HTML report in %s: %s", folder, exc
            )
