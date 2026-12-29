import argparse
import sys
from pathlib import Path

import yaml

from src.testing.reporting import comparison, load_run
from src.testing.test_framework import METERS, AmmeterTestFramework
from src.utils.config import DEFAULT_CONFIG


def run_devices(framework: AmmeterTestFramework, device: str | None) -> int:
    runs = []
    failed = False
    devices = [device] if device else framework.config.ports
    for name in devices:
        try:
            run = framework.run_test(name)
        except OSError as exc:
            print(f"{name}: {exc}", file=sys.stderr)
            failed = True
            continue

        runs.append(run)
        print(name, framework.config.directory / run["id"] / "run.json")
        stats = run["summary"]
        if not stats["attempts"]:
            print(f"{name}: no samples before deadline", file=sys.stderr)
            failed = True
        elif stats["valid"] < stats["attempts"]:
            first_error = next(row["error"] for row in run["samples"] if row["error"])
            print(f"{name}: {first_error}", file=sys.stderr)
            failed = True
        if run["missed_slots"]:
            print(
                f"{name}: missed {run['missed_slots']} sampling slots", file=sys.stderr
            )

    if runs:
        print(comparison(runs))
    return int(failed)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Sample local ammeters or compare archived runs."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG,
        help="YAML configuration for live runs",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--device", choices=METERS, help="Run one configured ammeter")
    mode.add_argument(
        "--compare",
        nargs="+",
        type=Path,
        metavar="RUN_JSON",
        help="Compare saved runs without starting emulators",
    )
    args = parser.parse_args(argv)
    try:
        if args.compare:
            runs = [load_run(path) for path in args.compare]
            for run in runs:
                print(run["device"], run["started_utc"], run["id"])
            print(comparison(runs))
            return 0
        return run_devices(AmmeterTestFramework(args.config), args.device)
    except (OSError, ValueError, yaml.YAMLError) as exc:
        print(exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
