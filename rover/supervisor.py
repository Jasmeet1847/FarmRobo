from __future__ import annotations

import math
import threading
import time
from dataclasses import dataclass

from rover.config import RoverConfig
from rover.drive import mix_drive, recover_forward_angular
from rover.motor_link import MotorLink
from rover.telemetry import TelemetryStore
from rover.weeder import WeederController, WeederInputs


@dataclass
class SupervisorState:
    linear: float = 0.0
    angular: float = 0.0
    teleop_received: bool = False
    estop: bool = False
    manual_hold: bool = True
    inhibit: bool = False
    weeder_armed: bool = False
    last_teleop_s: float = 0.0


class Supervisor:
    def __init__(self, cfg: RoverConfig):
        self.cfg = cfg
        self._lock = threading.RLock()
        self._last_telemetry_record_s = 0.0
        self.telemetry_store = TelemetryStore(cfg.telemetry.db_path)
        self.motor_link = MotorLink(
            mock=cfg.serial.mock,
            port=cfg.serial.port,
            baud=cfg.serial.baud,
            ack_timeout_s=cfg.serial.ack_timeout_s,
            reconnect_interval_s=cfg.serial.reconnect_interval_s,
        )
        self.weeder_controller = WeederController(cfg.weeder)
        self.state = SupervisorState()

    def _motor_status(self) -> dict[str, object]:
        drive_ack = self.motor_link.last_drive_ack
        weeder_ack = self.motor_link.last_weeder_ack
        prompt = ""
        if not drive_ack:
            prompt = self.motor_link.last_drive_error
        elif not weeder_ack:
            prompt = self.motor_link.last_weeder_error

        return {
            "ack": drive_ack and weeder_ack,
            "connected": self.motor_link.connected,
            "mock": self.motor_link.mock,
            "prompt": prompt,
            "drive_ack": drive_ack,
            "drive_prompt": self.motor_link.last_drive_error,
            "weeder_ack": weeder_ack,
            "weeder_prompt": self.motor_link.last_weeder_error,
        }

    def _command_status(self, applied_linear: float, applied_angular: float) -> dict[str, object]:
        return {
            "received": self.state.teleop_received,
            "requested": self._command_name(self.state.linear, self.state.angular),
            "applied": "Emergency stop" if self.state.estop else self._command_name(applied_linear, applied_angular),
        }

    def _command_name(self, linear: float, angular: float) -> str:
        deadband = self.cfg.drive.deadband
        forward = linear > deadband
        reverse = linear < -deadband
        left = angular < -deadband
        right = angular > deadband

        parts: list[str] = []
        if forward:
            parts.append("Forward")
        elif reverse:
            parts.append("Reverse")
        if left:
            parts.append("turn left")
        elif right:
            parts.append("turn right")
        return " + ".join(parts) if parts else "Stop"

    def apply_teleop(self, linear: float, angular: float) -> None:
        if not math.isfinite(linear) or not math.isfinite(angular):
            raise ValueError("Teleoperation commands must be finite numbers")
        with self._lock:
            self.state.linear = float(linear)
            self.state.angular = float(angular)
            self.state.teleop_received = True
            self.state.last_teleop_s = 0.0

    def set_estop(self, enabled: bool) -> bool:
        with self._lock:
            if enabled:
                self.state.estop = True
                self.state.weeder_armed = False
                self.state.manual_hold = True
                return self.motor_link.stop()
            ack = self.motor_link.clear_estop()
            self.state.estop = not ack
            return ack

    def set_manual_hold(self, enabled: bool) -> None:
        with self._lock:
            self.state.manual_hold = enabled
            if enabled:
                self.state.weeder_armed = False

    def arm_weeder(self) -> tuple[bool, str]:
        with self._lock:
            if not self.cfg.weeder.enabled:
                return False, "Weeder operation is disabled in configuration."
            if self.state.estop or self.motor_link.estop:
                return False, "Clear the emergency stop before arming the weeder."
            if not self.cfg.serial.mock and (
                not self.cfg.weeder.output_configured or not self.motor_link.supports_weeder_output
            ):
                return False, "Weeder outputs are not configured and verified for hardware."
            self.state.manual_hold = False
            self.state.weeder_armed = True
            return True, ""

    def clear_weeder_fault(self) -> None:
        with self._lock:
            self.weeder_controller.clear_fault()

    def tick(self, dt: float) -> dict[str, object]:
        with self._lock:
            self.state.last_teleop_s += dt
            linear = self.state.linear
            angular = self.state.angular

            if self.state.estop or self.state.last_teleop_s > self.cfg.serial.teleop_timeout_s:
                linear = 0.0
                angular = 0.0

            telemetry = self.motor_link.read_telemetry()
            if self.motor_link.estop or telemetry.estop:
                self.state.estop = True
                self.state.weeder_armed = False
                self.state.manual_hold = True
            if self.state.estop:
                linear = 0.0
                angular = 0.0
            drive_cmd = mix_drive(linear, angular, self.cfg.drive)
            weeder_inputs = WeederInputs(
                forward=drive_cmd.forward,
                angular=drive_cmd.angular,
                tool_current_ma=float(telemetry.tool_ma),
                limit_up=telemetry.lim_up,
                limit_down=telemetry.lim_dn,
                estop=self.state.estop,
                inhibit=self.state.manual_hold or self.state.inhibit,
                armed=self.state.weeder_armed,
            )
            weeder_cmd = self.weeder_controller.update(weeder_inputs, dt)

            drive_ack = self.motor_link.send_drive(drive_cmd.left, drive_cmd.right)
            weeder_ack = self.motor_link.send_weeder(weeder_cmd.rotate, weeder_cmd.lift)
            if not drive_ack or not weeder_ack:
                self.state.estop = True
                self.state.weeder_armed = False
                self.state.manual_hold = True

            status = {
                "command": self._command_status(drive_cmd.forward, drive_cmd.angular),
                "drive": {"left": drive_cmd.left, "right": drive_cmd.right, "forward": drive_cmd.forward, "angular": drive_cmd.angular},
                "weeder": {
                    "state": weeder_cmd.state.value,
                    "armed": self.state.weeder_armed,
                    "rotate": weeder_cmd.rotate,
                    "lift": weeder_cmd.lift,
                },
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
                    "estop": telemetry.estop or self.state.estop,
                    "lim_up": telemetry.lim_up,
                    "lim_dn": telemetry.lim_dn,
                },
                "esp32": self._motor_status(),
            }
            now = time.monotonic()
            if now - self._last_telemetry_record_s >= 1.0:
                self.telemetry_store.record_reading("supervisor", status)
                self._last_telemetry_record_s = now
            return status

    def snapshot(self) -> dict[str, object]:
        with self._lock:
            telemetry = self.motor_link.read_telemetry()
            applied_linear, applied_angular = recover_forward_angular(*self.motor_link.last_drive)
            return {
                "command": self._command_status(applied_linear, applied_angular),
                "drive": {"left": self.motor_link.last_drive[0], "right": self.motor_link.last_drive[1]},
                "weeder": {
                    "state": self.weeder_controller.state.value,
                    "armed": self.state.weeder_armed,
                    "rotate": self.motor_link.last_weeder[0],
                    "lift": int(self.motor_link.last_weeder[1]),
                },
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
                    "estop": telemetry.estop or self.state.estop,
                    "lim_up": telemetry.lim_up,
                    "lim_dn": telemetry.lim_dn,
                },
                "esp32": self._motor_status(),
            }

    def close(self) -> None:
        with self._lock:
            self.set_estop(True)
            self.motor_link.close()
            self.telemetry_store.close()
