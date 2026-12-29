import argparse
import sys
from pathlib import Path

import yaml

from src.testing.reporting import comparison, load_run
from src.testing.test_framework import METERS, AmmeterTestFramework
from src.utils.config import DEFAULT_CONFIG


def run_devices(framework: AmmeterTestFramework, device: str | None) -> int:
    runs = []
    exit_code = 0
    devices = [device] if device else framework.config.ports
    for name in devices:
        try:
            run = framework.run_test(name)
        except OSError as exc:
            print(f"{name}: {exc}", file=sys.stderr)
            exit_code = 1
            continue

        runs.append(run)
        print(name, framework.config.directory / run["id"] / "run.json")
        error = next((row["error"] for row in run["samples"] if row["error"]), None)
        if not run["samples"]:
            error = "No readings before the deadline"
        if error:
            print(f"{name}: {error}", file=sys.stderr)
            exit_code = 1
        missed = run["missed_slots"]
        if missed:
            print(f"{name}: missed {missed} sampling slots", file=sys.stderr)

    if runs:
        print(comparison(runs))
    return exit_code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run ammeter tests or compare results."
    )
    parser.add_argument(
        "--config", type=Path, default=DEFAULT_CONFIG, help="YAML settings file"
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--device", choices=METERS, help="Test one device")
    mode.add_argument(
        "--compare",
        nargs="+",
        type=Path,
        metavar="FILE",
        help="Compare saved JSON files",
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
