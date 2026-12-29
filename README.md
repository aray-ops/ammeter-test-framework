# Ammeter tests

This project tests three ammeter emulators over TCP. By default, it takes 10 readings from each device at 5 Hz and prints a summary.

## Run

Use Python 3.11 or 3.12. From the project folder, run these commands in a virtual environment.

```sh
python -m pip install -r requirements.txt
python main.py
```

PyYAML is the only runtime dependency. The program starts and stops Greenlee, ENTES and CIRCUTOR one at a time. To run just one, use `python main.py --device greenlee`.

## Results

Each run saves the readings, settings and errors in `results/<run_id>/run.json`. Open `report.html` in the same folder to see the chart. The JSON file is saved first. If the optional chart fails, the program prints a warning and keeps the readings.

Try comparing two of the included samples.

```sh
python main.py --compare samples/greenlee/run.json samples/entes/run.json
```

The summary shows the mean, median, sample standard deviation, minimum and maximum in amperes. Failed reads count toward the attempt total. Only valid readings contribute to the current statistics. A dash means the value is unavailable.

## Settings

Edit [config.yaml](config/config.yaml) or use `python main.py --config my.yaml`.

- Set the number of attempts, duration and frequency under `testing.sampling`. The first reading starts immediately. Sampling stops at the first limit reached. Set either the count or the duration to `null` to use the other limit alone.
- Set a device port to `0` if its default port is busy.
- Set `fail_every` to `3` to simulate a timeout on every third attempt. With 10 attempts, expect 7 valid readings per device and exit code 1.
- Set `reference_mode` to `true` to check the calculations with fixed inputs.

| Device | Fixed inputs | Expected reading |
| --- | --- | --- |
| Greenlee | 5 V / 10 Ω | 0.5 A |
| ENTES | 0.05 T × 1000 | 50 A |
| CIRCUTOR | 10 × 0.5 V × 0.005 s | 0.025 A |

Reference checks allow a relative tolerance of `1e-9` for rounding. A mismatch sets exit code 1 after all devices finish. The raw value and error stay in the JSON file. The current statistics exclude mismatches, while the mean absolute percentage error (`mape_pct`) includes every numeric reading.

`cv_pct` shows how much the readings vary relative to the mean. In normal mode each emulator generates its own random inputs, so these readings cannot tell us which physical meter is most accurate.

## Implementation notes

The starter script used ports 5001 to 5003 instead of the documented 5000 to 5002 and had its requests commented out. The runner now uses the configured ports and each emulator's command, including `-current` for CIRCUTOR.

The server opens its socket before the first request. The client sends one command, closes the write side and reads the full reply as a number. This avoids a fixed startup delay and handles replies split across TCP packets.

The sampler schedules reads from a single start time using a monotonic clock. If a read takes too long, the sampler records missed slots and continues with the current one. Check `missed_slots` separately from the success rate, which only covers attempted reads.

## Tests

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
```

[GitHub Actions](.github/workflows/tests.yml) runs the tests on Linux, Windows and macOS.
