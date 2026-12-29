import argparse
import json
import sys
from pathlib import Path

import yaml

from src.testing.reporting import comparison
from src.testing.test_framework import METERS, AmmeterTestFramework
from src.utils.config import DEFAULT_CONFIG


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Sample local ammeters or compare archived runs."
    )
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--device", choices=METERS)
    mode.add_argument("--compare", nargs="+", type=Path, metavar="RUN_JSON")
    args = parser.parse_args()
    runs = []
    failed = False
    if args.compare:
        for path in args.compare:
            run = json.loads(path.read_text(encoding="utf-8"))
            print(run["device"], run["started_utc"], run["id"])
            runs.append(run)
    else:
        framework = AmmeterTestFramework(args.config)
        for name in [args.device] if args.device else framework.config.ports:
            try:
                run = framework.run_test(name)
            except OSError as exc:
                print(f"{name}: {exc}", file=sys.stderr)
                failed = True
                continue
            runs.append(run)
            print(name, framework.config.directory / run["id"] / "run.json")
            if not run["samples"] or run["summary"]["success_pct"] != 100:
                failed = True
                print(
                    name,
                    next(
                        (r["error"] for r in run["samples"] if r["error"]), "No samples"
                    ),
                    file=sys.stderr,
                )
    print(comparison(runs))
    return int(failed)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, yaml.YAMLError, KeyError, TypeError) as exc:
        sys.exit(f"Input error: {exc}")
