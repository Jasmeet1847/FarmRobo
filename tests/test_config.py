from pathlib import Path

import pytest

from rover.config import load_config


def test_config_rejects_unknown_keys(tmp_path: Path):
    source = Path("config/rover.yaml").read_text(encoding="utf-8")
    invalid_config = tmp_path / "unknown-key.yaml"
    invalid_config.write_text(source.replace("serial:\n", "serial:\n  unexpected: true\n", 1), encoding="utf-8")

    with pytest.raises(ValueError, match="Unknown key.*unexpected"):
        load_config(invalid_config)


def test_config_loads_expected_values():
    cfg = load_config("config/rover.yaml")
    assert cfg.coverage.tool_width_m <= (
        cfg.coverage.row_spacing_m - 2 * cfg.coverage.crop_safe_margin_m
    )
    assert cfg.serial.baud == 115200
    assert cfg.weeder.work_speed == 0.7
    assert cfg.server.host == "127.0.0.1"
    assert cfg.serial.mock is True
    assert cfg.weeder.output_configured is False


@pytest.mark.parametrize(
    ("section", "old", "new", "message"),
    [
        ("drive", "max_linear: 1.0", "max_linear: 1.5", "drive.max_linear"),
        ("serial", "ack_timeout_s: 0.5", "ack_timeout_s: 0", "serial.ack_timeout_s"),
        ("serial", "ack_timeout_s: 0.5", "ack_timeout_s: 2.0", "shorter than watchdog_timeout_s"),
        ("serial", "watchdog_timeout_s: 1.5", "watchdog_timeout_s: 2.0", "must match the firmware"),
        ("weeder", "jam_retry_limit: 3", "jam_retry_limit: -1", "weeder.jam_retry_limit"),
    ],
)
def test_config_rejects_out_of_range_values(tmp_path: Path, section, old, new, message):
    source = Path("config/rover.yaml").read_text(encoding="utf-8")
    invalid_config = tmp_path / f"invalid-{section}.yaml"
    invalid_config.write_text(source.replace(old, new, 1), encoding="utf-8")

    with pytest.raises(ValueError, match=message):
        load_config(invalid_config)
