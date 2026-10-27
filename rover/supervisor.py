from __future__ import annotations

from dataclasses import dataclass

from rover.config import RoverConfig
from rover.drive import DriveCommand, mix_drive, recover_forward_angular
from rover.motor_link import MotorLink
from rover.telemetry import TelemetryStore
from rover.weeder import WeederController, WeederInputs


@dataclass
class SupervisorState:
    linear: float = 0.0
    angular: float = 0.0
    estop: bool = False
    manual_hold: bool = False
    inhibit: bool = False
    last_teleop_s: float = 0.0


class Supervisor:
    def __init__(self, cfg: RoverConfig):
        self.cfg = cfg
        self.telemetry_store = TelemetryStore(cfg.telemetry.db_path)
        self.motor_link = MotorLink(mock=cfg.serial.mock)
        self.weeder_controller = WeederController(cfg.weeder)
        self.state = SupervisorState()

    def apply_teleop(self, linear: float, angular: float) -> None:
        self.state.linear = float(linear)
        self.state.angular = float(angular)
        self.state.last_teleop_s = 0.0

    def set_estop(self, enabled: bool) -> None:
        self.state.estop = enabled
        if enabled:
            self.motor_link.stop()
            self.weeder_controller.clear_fault()
        else:
            self.motor_link.clear_estop()

    def set_manual_hold(self, enabled: bool) -> None:
        self.state.manual_hold = enabled

    def tick(self, dt: float) -> dict[str, object]:
        self.state.last_teleop_s += dt
        linear = self.state.linear
        angular = self.state.angular

        if self.state.estop:
            linear = 0.0
            angular = 0.0
        if self.state.last_teleop_s > 1.0:
            linear = 0.0
            angular = 0.0

        drive_cmd = mix_drive(linear, angular, self.cfg.drive)
        telemetry = self.motor_link.read_telemetry()
        weeder_inputs = WeederInputs(
            forward=drive_cmd.forward,
            angular=drive_cmd.angular,
            tool_current_ma=float(telemetry.tool_ma),
            limit_up=telemetry.lim_up,
            limit_down=telemetry.lim_dn,
            estop=self.state.estop,
            inhibit=self.state.manual_hold or self.state.inhibit,
        )
        weeder_cmd = self.weeder_controller.update(weeder_inputs, dt)

        self.motor_link.send_drive(drive_cmd.left, drive_cmd.right)
        self.motor_link.send_weeder(weeder_cmd.rotate, weeder_cmd.lift)

        status = {
            "drive": {"left": drive_cmd.left, "right": drive_cmd.right, "forward": drive_cmd.forward, "angular": drive_cmd.angular},
            "weeder": {"state": weeder_cmd.state.value, "rotate": weeder_cmd.rotate, "lift": weeder_cmd.lift},
            "coverage": {
                "row_spacing_m": self.cfg.coverage.row_spacing_m,
                "tool_width_m": self.cfg.coverage.tool_width_m,
                "target_speed_mps": self.cfg.coverage.target_speed_mps,
                "crop_safe_margin_m": self.cfg.coverage.crop_safe_margin_m,
            },
            "telemetry": {
                "vbat_mv": telemetry.vbat_mv,
                "left_ma": telemetry.left_ma,
                "right_ma": telemetry.right_ma,
                "tool_ma": telemetry.tool_ma,
                "uptime_ms": telemetry.uptime_ms,
                "estop": telemetry.estop,
                "lim_up": telemetry.lim_up,
                "lim_dn": telemetry.lim_dn,
            },
        }
        self.telemetry_store.record_reading("supervisor", status)
        return status

    def snapshot(self) -> dict[str, object]:
        telemetry = self.motor_link.read_telemetry()
        return {
            "drive": {"left": self.motor_link.last_drive[0], "right": self.motor_link.last_drive[1]},
            "weeder": {"state": self.weeder_controller.state.value, "rotate": self.motor_link.last_weeder[0], "lift": int(self.motor_link.last_weeder[1])},
            "coverage": {
                "row_spacing_m": self.cfg.coverage.row_spacing_m,
                "tool_width_m": self.cfg.coverage.tool_width_m,
                "target_speed_mps": self.cfg.coverage.target_speed_mps,
                "crop_safe_margin_m": self.cfg.coverage.crop_safe_margin_m,
            },
            "telemetry": {
                "vbat_mv": telemetry.vbat_mv,
                "left_ma": telemetry.left_ma,
                "right_ma": telemetry.right_ma,
                "tool_ma": telemetry.tool_ma,
                "uptime_ms": telemetry.uptime_ms,
                "estop": telemetry.estop,
                "lim_up": telemetry.lim_up,
                "lim_dn": telemetry.lim_dn,
            },
        }
