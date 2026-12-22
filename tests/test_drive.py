import math

import pytest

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


def test_drive_mixing_clamps_to_configured_limits():
    cfg = load_config("config/rover.yaml")
    cmd = mix_drive(10.0, 10.0, cfg.drive)
    assert -1.0 <= cmd.left <= 1.0
    assert -1.0 <= cmd.right <= 1.0
    assert cmd.left == 0
    assert cmd.right > 0


def test_drive_mixing_rejects_non_finite_commands():
    cfg = load_config("config/rover.yaml")
    with pytest.raises(ValueError, match="finite"):
        mix_drive(math.nan, 0.0, cfg.drive)
