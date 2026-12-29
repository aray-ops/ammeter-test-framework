# Ammeter QA

Run three current emulators over loopback TCP, inspect sampling quality and compare stored runs. Each device runs in its own thread during its test. The default command tests the devices sequentially, ten requests per device at 5 Hz.

## Quick start

Use Python 3.11 or 3.12. From the repository root, create and activate a virtual environment.

```sh
python3 -m venv .venv
source .venv/bin/activate
```

On Windows PowerShell, use `py -3.12 -m venv .venv` followed by `.\.venv\Scripts\Activate.ps1`.

```sh
python -m pip install -r requirements.txt
python main.py
python main.py --device greenlee
python main.py --compare samples/greenlee/run.json samples/entes/run.json samples/circutor/run.json
```

PyYAML is the sole runtime dependency. For development, install pytest and Ruff as well.

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
```

The GitHub Actions workflow runs these checks on Linux, macOS and Windows. Integration tests use OS-assigned ports. Timing tests use a simulated monotonic clock.

## Running experiments

Edit [config/config.yaml](config/config.yaml) or pass a copy with `python main.py --config my.yaml`. To run one device from Python, use the same API as the CLI.

```python
from src.testing.test_framework import AmmeterTestFramework

run = AmmeterTestFramework().run_test("entes")
print(run["summary"]["mean_a"])
```

| Setting | Meaning |
| --- | --- |
| measurements_count | Maximum attempted reads, including failures. Set to null for a duration-only run. |
| total_duration_seconds | Exclusive deadline for starting reads. Set to null for a count-only run. |
| sampling_frequency_hz | Positive target rate per device. The first request is due immediately. |
| timeout_seconds | Socket operation timeout. An in-flight read may finish after the deadline. |
| reference_mode | Use fixed inputs for a repeatable formula check. |
| fail_every | Simulate a timeout before every Nth request. Zero disables injection. |
| ammeters | Device names and local ports. Set a port to 0 to select a free port automatically. |
| result_management | Output directory relative to the working directory and a switch for offline HTML reports. |

At least one limit is required. With both limits the first reached wins. At 5 Hz the default ten targets span 0 to 1.8 seconds. Each target is calculated from the original monotonic start to avoid accumulating read latency. A late wake-up uses the current slot and skips older ones. This is best-effort scheduling on a general-purpose OS. Inspect missed slots, maximum lateness and latency alongside the valid count. Runs are held in memory until completion and intended for bounded experiments.

## Results and interpretation

Each completed device run prints its JSON path. Open the adjacent `report.html` locally to inspect the time series and hover over individual points. Each UUID folder stores a UTC timestamp, parameters, protocol metadata, raw attempts, errors and aggregate metrics. The JSON file is published by renaming a temporary file. Compare any saved JSON paths with `--compare`. The [sample runs](samples/) were captured with random inputs.

Failed reads remain in the timeline and are excluded from current statistics. A missing metric appears as a dash in the CLI and null in JSON. Standard deviation uses the sample convention (n − 1). CV is 100 times standard deviation divided by the absolute mean. A single reading cannot establish precision. Empty runs, read failures and bind errors give a nonzero exit status. A failed device does not prevent the next one from running.

### Checking accuracy

Random mode varies the underlying signal independently for every read. Its CV describes observed variability, including the signal itself. The three ranges even differ in scale. Ranking sensor accuracy from these values would be misleading.

Set `reference_mode: true` to check the full calculation and transport path against these independent expected outputs.

| Device | Fixed inputs | Expected current |
| --- | --- | --- |
| Greenlee | 5 V / 10 ohms | 0.5 A |
| ENTES | 0.05 T × 1000 | 50 A |
| CIRCUTOR | 10 × 0.5 V × 0.005 s, using the supplied integration model | 0.025 A |

For equivalent trials compare valid fractions first, then mean absolute percentage error (MAPE) and CV. Lower MAPE indicates closer agreement with the expected value. Lower CV indicates higher repeatability under fixed inputs. The deterministic reference models should tie within floating-point tolerance. A physical accuracy ranking would require repeated observations of a shared calibrated source. For a recovery check set `fail_every: 3` with ten attempts. Expect seven valid readings, three errors and exit code 1.

## Implementation notes

- The original launcher used ports 5001 to 5003 and disabled its requests. The configuration now defaults to the documented 5000 to 5002. Each emulator owns its full command, including the missing CIRCUTOR suffix `-current`.
- The original client printed a single receive buffer. The client now returns a finite float. Each request uses one connection, with a write half-close to frame the command and a bounded read to EOF for the reply. Both endpoints were updated together. External clients must half-close after sending.
- The base class binds synchronously before starting the worker. Context-managed shutdown replaces the startup delay and daemon lifetime. The three supplied formulas remain intact. Fixed inputs replace random draws only in reference mode.
- The incomplete framework stub and example were replaced by a single entry point and a reusable runner. Sampling accepts a callable, keeping scheduling independent of TCP. Register a new emulator with its reference value in `METERS` and add its port to YAML.
- Standard-library statistics, JSON and inline SVG keep the installation small. Generated runs, editor files and bytecode stay out of version control.
