from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class TelemetryFrame:
    vbat_mv: int
    left_ma: int
    right_ma: int
    tool_ma: int
    uptime_ms: int
    estop: bool
    lim_up: bool
    lim_dn: bool


class MockMotorBackend:
    def __init__(self) -> None:
        self.drive_cmd = (0.0, 0.0)
        self.weeder_cmd = (0.0, 0.0)
        self.uptime_ms = 0
        self.lift_position = 0.0
        self.tool_speed = 0.0
        self.tool_current = 0.0
        self.estop = False
        self.lim_up = False
        self.lim_dn = True

    def apply_drive(self, left: float, right: float) -> None:
        self.drive_cmd = (float(left), float(right))

    def apply_weeder(self, rotate: float, lift: int) -> None:
        self.weeder_cmd = (float(rotate), float(lift))
        self.tool_speed = float(rotate)
        if lift == -1:
            self.lift_position = max(0.0, self.lift_position - 0.3)
        elif lift == 1:
            self.lift_position = min(1.0, self.lift_position + 0.3)

        if self.lift_position <= 0.0:
            self.lim_dn = True
            self.lim_up = False
        elif self.lift_position >= 1.0:
            self.lim_dn = False
            self.lim_up = True
        else:
            self.lim_dn = False
            self.lim_up = False

        if abs(self.tool_speed) > 0.0 and self.lift_position < 0.95:
            self.tool_current = 5500.0 + abs(self.tool_speed) * 8000.0
        elif abs(self.tool_speed) > 0.0 and self.lift_position >= 0.95:
            self.tool_current = 2000.0 + abs(self.tool_speed) * 3000.0
        else:
            self.tool_current = 0.0

    def telemetry(self) -> TelemetryFrame:
        self.uptime_ms += 50
        vbat_mv = 19200
        left_ma = int(abs(self.drive_cmd[0]) * 7000)
        right_ma = int(abs(self.drive_cmd[1]) * 7000)
        return TelemetryFrame(
            vbat_mv=vbat_mv,
            left_ma=left_ma,
            right_ma=right_ma,
            tool_ma=int(self.tool_current),
            uptime_ms=self.uptime_ms,
            estop=self.estop,
            lim_up=self.lim_up,
            lim_dn=self.lim_dn,
        )


class MotorLink:
    def __init__(self, mock: bool = True) -> None:
        self.mock = mock
        self.backend = MockMotorBackend() if mock else None
        self.last_drive = (0.0, 0.0)
        self.last_weeder = (0.0, 0.0)
        self.estop = False

    def send_drive(self, left: float, right: float) -> None:
        if self.estop:
            left = 0.0
            right = 0.0
        self.last_drive = (float(left), float(right))
        if self.mock and self.backend is not None:
            self.backend.estop = self.estop
            self.backend.apply_drive(left, right)

    def send_weeder(self, rotate: float, lift: int) -> None:
        if self.estop:
            rotate = 0.0
            lift = 1
        self.last_weeder = (float(rotate), float(lift))
        if self.mock and self.backend is not None:
            self.backend.estop = self.estop
            self.backend.apply_weeder(rotate, int(lift))

    def read_telemetry(self) -> TelemetryFrame:
        if self.mock and self.backend is not None:
            self.backend.estop = self.estop
            return self.backend.telemetry()
        return TelemetryFrame(vbat_mv=19200, left_ma=0, right_ma=0, tool_ma=0, uptime_ms=0, estop=self.estop, lim_up=False, lim_dn=True)

    def stop(self) -> None:
        self.estop = True
        self.send_drive(0.0, 0.0)
        self.send_weeder(0.0, 1)

    def clear_estop(self) -> None:
        self.estop = False
        if self.mock and self.backend is not None:
            self.backend.estop = False
            self.backend.apply_drive(0.0, 0.0)
            self.backend.apply_weeder(0.0, 0)
