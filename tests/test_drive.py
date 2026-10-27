from rover.config import load_config
from rover.drive import mix_drive


def test_drive_mixing_deadband_and_signs():
    cfg = load_config("config/rover.yaml")
    cmd = mix_drive(0.4, 0.2, cfg.drive)
    assert cmd.left > 0
    assert cmd.right > 0
    assert cmd.left != cmd.right

    cmd = mix_drive(0.0, 0.0, cfg.drive)
    assert cmd.left == 0.0
    assert cmd.right == 0.0
