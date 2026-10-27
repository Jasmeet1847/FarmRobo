from rover.config import load_config
from rover.supervisor import Supervisor

CFG = load_config("config/rover.yaml")


def test_supervisor_applies_teleop_to_mock_motor_link():
    supervisor = Supervisor(CFG)

    supervisor.apply_teleop(1.0, 0.0)
    status = supervisor.tick(0.1)

    assert status["drive"]["left"] > 0
    assert status["drive"]["right"] > 0
    assert supervisor.motor_link.last_drive == (status["drive"]["left"], status["drive"]["right"])
    assert supervisor.motor_link.backend.drive_cmd == (status["drive"]["left"], status["drive"]["right"])


def test_supervisor_estop_blocks_subsequent_ticks():
    supervisor = Supervisor(CFG)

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
