# Ammeter test framework

`python main.py` starts Greenlee, ENTES and CIRCUTOR in turn. Each emulator runs on a local TCP socket while the client takes ten readings at 5 Hz. A default run takes about six seconds and produces one JSON file and one HTML chart per device.

## Run locally

Use Python 3.11 or 3.12. From the repository root on macOS or Linux, run

```sh
python3 -m venv .venv
source .venv/bin/activate
```

On Windows PowerShell, use `py -3.12 -m venv .venv` and `.\.venv\Scripts\Activate.ps1`.

```sh
python -m pip install -r requirements.txt
python main.py
```

PyYAML is the only runtime dependency. To test one device, use `python main.py --device entes`. If a port is busy, set it to `0` in [config.yaml](config/config.yaml) to let the OS choose an available port.

The same runner can be called from Python.

```python
from src.testing.test_framework import AmmeterTestFramework

run = AmmeterTestFramework().run_test("entes")
print(run["summary"]["mean_a"])
```

## Read and compare results

Open `results/<run_id>/report.html` locally. Hover over a point to see its current or error. The adjacent `run.json` contains the full UUID, start time in UTC, settings, raw samples and summary.

Try comparing the [included runs](samples/) without starting any emulators.

```sh
python main.py --compare samples/greenlee/run.json samples/entes/run.json samples/circutor/run.json
```

Each row shows the first eight characters of the run ID. For example, the Greenlee sample `b09467b8` has a mean of 0.347 A and a median of 0.130 A. Its largest reading, 1.315 A, pulls the mean up. This is why the report includes both statistics.

Failed reads stay in the timeline. Only valid readings contribute to the mean, median, sample standard deviation, minimum and maximum. A dash in the table corresponds to a missing value in JSON. Standard deviation requires at least two readings.

## Sampling and error handling

Copy [config/config.yaml](config/config.yaml) and pass the copy with `python main.py --config my.yaml`.

| Setting | Behavior |
| --- | --- |
| `measurements_count` | Maximum number of attempts, including failures. Use `null` to run by duration alone. |
| `total_duration_seconds` | Deadline for starting a read. Use `null` to run by count alone. |
| `sampling_frequency_hz` | Target reads per second for each device. |
| `timeout_seconds` | Timeout per socket operation. A read in progress can finish after the sampling deadline. |
| `fail_every` | Replace every Nth request with a simulated timeout. Zero disables it. |
| `reference_mode` | Use the fixed inputs below instead of random draws. |
| `result_management` | Set the output directory and toggle HTML generation with `visualization`. |

At least one limit must be set. If both are set, the first limit reached stops sampling. The default schedule starts at 0 s and ends at 1.8 s. Each target is measured from the same monotonic start, so a slow read does not shift every later target.

For example, at 4 Hz a read that takes 550 ms skips the 250 ms slot. The next read uses the 500 ms slot and starts 50 ms late. Check `missed_slots` alongside `max_lateness_ms` and `mean_latency_ms`. The success percentage only counts attempted reads. Missed slots produce a warning. A device that fails to bind, returns no samples or has a failed read causes exit code 1 after the remaining devices finish.

For a quick recovery test, set `fail_every` to 3 and keep the ten default attempts. Expect seven valid readings per device and errors on attempts 3, 6 and 9. Samples stay in memory until each device finishes, so choose limits appropriate for the available memory.

## What the accuracy check measures

The emulators draw different inputs on every request. In random mode, the spread of readings reflects the changing signal. To check the formulas and TCP path against known values, set `reference_mode` to `true`.

| Device | Fixed inputs | Expected output |
| --- | --- | --- |
| Greenlee | 5 V / 10 ohms | 0.5 A |
| ENTES | 0.05 T × 1000 | 50 A |
| CIRCUTOR | 10 × 0.5 V × 0.005 s using the supplied model | 0.025 A |

Mean absolute percentage error (`mape_pct`) measures deviation from each expected output. The coefficient of variation (`cv_pct`) is the sample standard deviation divided by the absolute mean, expressed as a percentage. With fixed inputs all three models should return the expected values within floating-point tolerance. Ranking physical instruments would require repeated readings of the same calibrated source.

## Changes to the starter code

- The launcher used ports 5001 through 5003 and had its requests commented out. The YAML file now uses the documented ports 5000 through 5002. The client gets each command from the emulator, including the required CIRCUTOR suffix `-current`.
- The server binds before the worker thread starts. Shutdown closes the socket and joins the thread, replacing the original five-second startup delay.
- The client used to print the first TCP buffer. It now returns a finite float. The client closes the write side after sending one command, and the server closes the connection after replying. This lets both sides detect the end of a message even if TCP splits it across packets.
- The runner passes a read function to the sampler. This keeps timing tests independent of sockets and lets them advance a simulated clock without waiting in real time.

## Development

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
```

[GitHub Actions](.github/workflows/tests.yml) runs pytest on Ubuntu with Python 3.11 and 3.12, and on Windows and macOS Intel with Python 3.12. Ruff runs once on Ubuntu with Python 3.12. Select `macos-latest` in a manual workflow run to use Apple Silicon.
