from __future__ import annotations

import math
from dataclasses import dataclass

from rover.config import DriveConfig


@dataclass(frozen=True)
class DriveCommand:
    left: float
    right: float
    forward: float
    angular: float


def mix_drive(linear: float, angular: float, cfg: DriveConfig) -> DriveCommand:
    if not math.isfinite(linear) or not math.isfinite(angular):
        raise ValueError("Drive commands must be finite numbers")

    linear = max(-cfg.max_linear, min(cfg.max_linear, float(linear)))
    angular = max(-cfg.max_angular, min(cfg.max_angular, float(angular)))
    linear = 0.0 if abs(linear) < cfg.deadband else float(linear)
    angular = 0.0 if abs(angular) < cfg.deadband else float(angular)

    left = linear - angular
    right = linear + angular

    max_value = max(abs(left), abs(right), 1.0)
    left /= max_value
    right /= max_value

    if cfg.invert_left:
        left = -left
    if cfg.invert_right:
        right = -right

    return DriveCommand(
        left=float(left),
        right=float(right),
        forward=(left + right) / 2.0,
        angular=(right - left) / 2.0,
    )


def recover_forward_angular(left: float, right: float) -> tuple[float, float]:
    return (left + right) / 2.0, (right - left) / 2.0
