import json
import socket
from dataclasses import replace
from io import BytesIO
from pathlib import Path
from unittest.mock import DEFAULT, patch

import pytest
import yaml

from Ammeters.client import request_current_from_ammeter
from main import main
from src.testing.reporting import comparison
from src.testing.sampling import sample, summarize
from src.testing.test_framework import METERS, AmmeterTestFramework
from src.utils.config import load_config


@pytest.fixture
def config(tmp_path: Path) -> Path:
    """Give each test its own settings, independent of the user's config.yaml."""
    doc = {
        "testing": {
            "sampling": {
                "measurements_count": 3,
                "sampling_frequency_hz": 100,
                "total_duration_seconds": None,
            },
            "reference_mode": True,
            "timeout_seconds": 0.5,
            "fail_every": 0,
        },
        "ammeters": dict.fromkeys(METERS, 0),
        "result_management": {"directory": str(tmp_path), "visualization": True},
    }
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(doc), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "device,expected,command",
    [
        ("greenlee", 0.5, "MEASURE_GREENLEE -get_measurement"),
        ("entes", 50, "MEASURE_ENTES -get_data"),
        ("circutor", 0.025, "MEASURE_CIRCUTOR -get_measurement -current"),
    ],
)
def test_reference_over_tcp(config, device, expected, command):
    run = AmmeterTestFramework(config).run_test(device)
    assert run["command"] == command
    assert [r["current_a"] for r in run["samples"]] == pytest.approx([expected] * 3)
    assert run["summary"]["mape_pct"] == pytest.approx(0)
    folder = config.parent / run["id"]
    assert json.loads((folder / "run.json").read_text()) == run
    assert "<svg" in (folder / "report.html").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "name,lo,hi", [("greenlee", 0.01, 100), ("entes", 5, 200), ("circutor", 0.001, 0.1)]
)
def test_protocol_recovers(name, lo, hi):
    meter = METERS[name][0](0)
    with meter.running() as port:
        for bad in (b"bad", meter.get_current_command + b"x"):
            with pytest.raises(ValueError, match="rejected the command"):
                request_current_from_ammeter(port, bad)
        assert lo <= request_current_from_ammeter(port, meter.get_current_command) <= hi


@pytest.mark.parametrize("raw", [b"", b"nan", b"inf", b"broken", b"1" * 65])
def test_invalid_payload(raw):
    with patch("socket.create_connection") as connect:
        peer = connect.return_value.__enter__.return_value
        peer.makefile.return_value = BytesIO(raw)
        with pytest.raises(ValueError):
            request_current_from_ammeter(1, b"read")


def test_port_conflict(config):
    framework = AmmeterTestFramework(config)
    with socket.socket() as busy:
        busy.bind(("127.0.0.1", 0))
        busy.listen()
        framework.config = replace(
            framework.config, ports={"entes": busy.getsockname()[1]}
        )
        with pytest.raises(OSError):
            framework.run_test("entes")


def test_failure_history(config):
    framework = AmmeterTestFramework(config)
    framework.config = replace(framework.config, fail_every=2)
    partial = framework.run_test("entes")
    assert partial["summary"]["valid"] == 2
    assert partial["summary"]["mean_a"] == 50
    assert "TimeoutError" in partial["samples"][1]["error"]
    framework.config = replace(framework.config, fail_every=1)
    failed = framework.run_test("entes")
    assert failed["summary"]["mean_a"] is None
    assert failed["id"] != partial["id"]
    assert "0/3" in comparison([partial, failed])


@pytest.mark.parametrize(
    "count,duration,hz",
    [
        (None, None, 1),
        (0, 1, 2),
        (True, 1, 2),
        (1, -1, 2),
        (2, None, 0),
        (2, None, float("nan")),
    ],
)
def test_invalid_settings(config, count, duration, hz):
    doc = yaml.safe_load(config.read_text())
    doc["testing"]["sampling"].update(
        measurements_count=count,
        total_duration_seconds=duration,
        sampling_frequency_hz=hz,
    )
    config.write_text(yaml.safe_dump(doc))
    with pytest.raises(ValueError):
        load_config(config)


def test_statistics():
    def row(v):
        return {
            "current_a": v,
            "latency_s": 0.001,
            "scheduled_s": 0,
            "started_s": 0.002,
        }

    result = summarize([row(v) for v in (1, 3, 2, None)], 2)
    assert result["mean_a"] == result["median_a"] == 2
    assert result["min_a"] == 1 and result["max_a"] == 3
    assert result["stdev_a"] == 1 and result["cv_pct"] == 50
    assert result["mape_pct"] == pytest.approx(100 / 3)
    assert result["success_pct"] == 75
    assert summarize([row(1)], None)["stdev_a"] is None
    assert summarize([], None)["mean_a"] is None


@pytest.mark.parametrize(
    "count,duration,hz,cost,starts,missed",
    [
        (None, 1, 4, 0.03, [0, 0.25, 0.5, 0.75], 0),
        (2, 1, 4, 0.03, [0, 0.25], 0),
        (5, 0.5, 4, 0.03, [0, 0.25], 0),
        (3, None, 4, 0.55, [0, 0.55, 1.1], 2),
        (None, 1, 4, 1.1, [0], 3),
        (1, 1, 4, 1.1, [0], 0),
        (None, 0.6, 4, 0.7, [0], 2),
        (None, 0.07, 100, 0.08, [0], 6),
    ],
)
def test_schedule(config, count, duration, hz, cost, starts, missed):
    now = 0

    def advance(delta):
        nonlocal now
        now += delta

    def read():
        advance(cost)
        return 1.0

    cfg = replace(load_config(config), count=count, duration=duration, hz=hz)
    result = sample(read, cfg, clock=lambda: now, sleep=advance)
    assert [r["started_s"] for r in result["samples"]] == pytest.approx(starts)
    assert result["missed_slots"] == missed


@pytest.mark.parametrize("visualize", [True, False])
def test_cli_exit_status(config, capsys, visualize):
    doc = yaml.safe_load(config.read_text())
    doc["testing"]["fail_every"] = 2
    doc["result_management"]["visualization"] = visualize
    config.write_text(yaml.safe_dump(doc))
    assert main(["--config", str(config), "--device", "greenlee"]) == 1
    assert "Simulated timeout" in capsys.readouterr().err
    path = next(config.parent.glob("*/run.json"))
    assert path.with_name("report.html").exists() == visualize
    assert main(["--compare", str(path)]) == 0
    assert "2/3" in capsys.readouterr().out


@pytest.mark.parametrize(
    "content",
    ["{", "{}", '{"id":"abc","device":"entes","started_utc":"now","summary":{}}'],
)
def test_invalid_archive(tmp_path, capsys, content):
    path = tmp_path / "broken.json"
    path.write_text(content)
    assert main(["--compare", str(path)]) == 1
    assert path.name in capsys.readouterr().err


def test_same_device_comparison(config):
    framework = AmmeterTestFramework(config)
    runs = [framework.run_test("entes") for _ in range(2)]
    table = comparison(runs)
    for run in runs:
        assert run["id"][:8] in table


def test_empty_output_directory(config):
    doc = yaml.safe_load(config.read_text())
    doc["result_management"]["directory"] = " "
    config.write_text(yaml.safe_dump(doc))
    with pytest.raises(ValueError, match="directory"):
        load_config(config)


def test_timeout_does_not_stop_other_devices(config, capsys):
    with patch(
        "src.testing.test_framework.request_current_from_ammeter",
        wraps=request_current_from_ammeter,
        side_effect=[TimeoutError("read timed out")] + [DEFAULT] * 8,
    ):
        assert main(["--config", str(config)]) == 1
    output = capsys.readouterr()
    assert "read timed out" in output.err
    assert "2/3" in output.out
    assert output.out.count("3/3") == 2
    assert len(list(config.parent.glob("*/run.json"))) == 3


def test_reference_mismatch_fails_and_preserves_reading(config, capsys):
    with patch.object(
        METERS["greenlee"][0], "measure_current", side_effect=[0.5, 1.0, 0.5]
    ):
        assert main(["--config", str(config), "--device", "greenlee"]) == 1
    output = capsys.readouterr()
    assert "expected 0.5 A" in output.err
    assert "2/3" in output.out
    path = next(config.parent.glob("*/run.json"))
    run = json.loads(path.read_text())
    assert run["samples"][1]["current_a"] == 1.0
    assert run["samples"][1]["error"]
    assert run["summary"]["mean_a"] == 0.5
    assert run["summary"]["mape_pct"] == pytest.approx(100 / 3)
    assert run["summary"]["success_pct"] == pytest.approx(200 / 3)
    assert "expected 0.5 A" in path.with_name("report.html").read_text(encoding="utf-8")


@pytest.mark.parametrize("reading,valid", [(0.5 + 1e-12, 3), (0.5 + 1e-8, 0)])
def test_reference_tolerance(config, reading, valid):
    with patch.object(METERS["greenlee"][0], "measure_current", return_value=reading):
        run = AmmeterTestFramework(config).run_test("greenlee")
    assert run["summary"]["valid"] == valid
    assert run["summary"]["mape_pct"] > 0


def test_random_mode_does_not_check_reference(config):
    framework = AmmeterTestFramework(config)
    framework.config = replace(framework.config, reference=False)
    with patch.object(METERS["greenlee"][0], "measure_current", return_value=1.0):
        run = framework.run_test("greenlee")
    assert run["summary"]["valid"] == 3
    assert run["summary"]["mape_pct"] is None


@pytest.mark.parametrize("error", [OSError("disk error"), RuntimeError("chart error")])
def test_report_failure_keeps_json(config, caplog, error):
    with patch("src.testing.reporting.report", side_effect=error):
        assert main(["--config", str(config), "--device", "entes"]) == 0
    path = next(config.parent.glob("*/run.json"))
    assert json.loads(path.read_text())["summary"]["valid"] == 3
    assert not path.with_name("report.html").exists()
    assert str(error) in caplog.text
    assert main(["--compare", str(path)]) == 0


def test_json_failure_still_fails_run(config, capsys):
    with patch("pathlib.Path.replace", side_effect=OSError("cannot save JSON")):
        assert main(["--config", str(config), "--device", "entes"]) == 1
    assert "cannot save JSON" in capsys.readouterr().err
    assert not list(config.parent.glob("*/report.html"))


def test_html_write_error_does_not_mask_reference_failure(
    config, monkeypatch, capsys, caplog
):
    write = Path.write_text

    def fail_html(path, content, **kwargs):
        if path.name == "report.tmp":
            write(path, "partial")
            raise OSError("HTML write failed")
        return write(path, content, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_html)
    with patch.object(METERS["greenlee"][0], "measure_current", return_value=1.0):
        assert main(["--config", str(config), "--device", "greenlee"]) == 1
    assert "Reference mismatch" in capsys.readouterr().err
    assert "HTML write failed" in caplog.text
    path = next(config.parent.glob("*/run.json"))
    assert list(path.parent.iterdir()) == [path]
    stats = json.loads(path.read_text())["summary"]
    assert stats["valid"] == 0
    assert stats["mape_pct"] == 100
