from dataclasses import replace
from pathlib import Path
import threading
from types import SimpleNamespace

import pytest

from rover.config import load_config
from rover.supervisor import Supervisor, SupervisorState

CFG = load_config("config/rover.yaml")


def mock_config(db_path: Path):
    return replace(
        CFG,
        serial=replace(CFG.serial, mock=True),
        telemetry=replace(CFG.telemetry, db_path=str(db_path)),
    )


def test_supervisor_applies_teleop_to_mock_motor_link(tmp_path: Path):
    supervisor = Supervisor(mock_config(tmp_path / "telemetry.sqlite"))

    supervisor.apply_teleop(1.0, 0.0)
    status = supervisor.tick(0.1)

    assert status["drive"]["left"] > 0
    assert status["drive"]["right"] > 0
    assert supervisor.motor_link.last_drive == (status["drive"]["left"], status["drive"]["right"])
    assert supervisor.motor_link.backend.drive_cmd == (status["drive"]["left"], status["drive"]["right"])


def test_supervisor_estop_blocks_subsequent_ticks(tmp_path: Path):
    supervisor = Supervisor(mock_config(tmp_path / "telemetry.sqlite"))

    supervisor.apply_teleop(1.0, 0.0)
    supervisor.tick(0.1)
    supervisor.set_estop(True)

    assert supervisor.motor_link.backend.estop is True
    assert supervisor.motor_link.last_drive == (0.0, 0.0)

    supervisor.apply_teleop(1.0, 0.0)
    status = supervisor.tick(0.1)

    assert status["drive"]["left"] == 0.0
    assert status["drive"]["right"] == 0.0
    assert supervisor.motor_link.backend.estop is True

    supervisor.set_estop(False)
    assert supervisor.motor_link.backend.estop is False


def test_motor_status_does_not_hide_drive_nack_behind_weeder_ack():
    supervisor = object.__new__(Supervisor)
    supervisor.motor_link = SimpleNamespace(
        last_drive_ack=False,
        last_drive_error="NACK drive",
        last_weeder_ack=True,
        last_weeder_error="",
        connected=True,
        mock=False,
    )

    status = supervisor._motor_status()

    assert status["ack"] is False
    assert status["prompt"] == "NACK drive"
    assert status["drive_ack"] is False
    assert status["weeder_ack"] is True


def test_supervisor_reports_received_and_applied_forward_command():
    supervisor = object.__new__(Supervisor)
    supervisor.cfg = CFG
    supervisor._lock = threading.RLock()
    supervisor.state = SupervisorState()

    supervisor.apply_teleop(1.0, 0.0)
    status = supervisor._command_status(1.0, 0.0)

    assert status == {
        "received": True,
        "requested": "Forward",
        "applied": "Forward",
    }


def test_supervisor_names_combined_forward_and_turn_command():
    supervisor = object.__new__(Supervisor)
    supervisor.cfg = CFG
    supervisor.state = SupervisorState()

    assert supervisor._command_name(1.0, -1.0) == "Forward + turn left"


def test_supervisor_expires_stale_teleop_command(tmp_path: Path):
    supervisor = Supervisor(mock_config(tmp_path / "telemetry.sqlite"))
    supervisor.apply_teleop(1.0, 0.0)
    supervisor.tick(0.1)

    status = supervisor.tick(CFG.serial.teleop_timeout_s + 0.1)

    assert status["drive"]["left"] == 0.0
    assert status["drive"]["right"] == 0.0


def test_supervisor_refuses_hardware_weeder_without_verified_outputs(tmp_path: Path):
    hardware_cfg = mock_config(tmp_path / "telemetry.sqlite")
    hardware_cfg = replace(hardware_cfg, serial=replace(hardware_cfg.serial, mock=False))
    supervisor = Supervisor(hardware_cfg)

    armed, reason = supervisor.arm_weeder()

    assert armed is False
    assert "not configured and verified" in reason
    assert supervisor.state.weeder_armed is False


def test_supervisor_rejects_non_finite_teleop():
    supervisor = object.__new__(Supervisor)
    supervisor._lock = threading.RLock()
    supervisor.state = SupervisorState()

    with pytest.raises(ValueError, match="finite"):
        supervisor.apply_teleop(float("nan"), 0.0)
