from __future__ import annotations

import math
import threading
import time
import uuid
from dataclasses import dataclass

try:
    import serial  # type: ignore
except ImportError:  # pragma: no cover - handled gracefully when dependency is absent
    serial = None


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


def _port_candidates() -> list[str]:
    if serial is None:
        return []

    list_ports = getattr(getattr(serial, "tools", None), "list_ports", None)
    if list_ports is None:
        try:
            from serial.tools import list_ports
        except Exception:
            return []

    ports = list(list_ports.comports())
    if not ports:
        return []

    matching: list[str] = []
    fallback: list[str] = []
    keywords = ("esp32", "cp210", "ch340", "usb serial", "usb-to-uart", "silicon labs", "uart", "cdc")

    for port in ports:
        device = (getattr(port, "device", "") or "").strip()
        description = (getattr(port, "description", "") or "").lower()
        manufacturer = (getattr(port, "manufacturer", "") or "").lower()

        if any(keyword in description or keyword in manufacturer for keyword in keywords):
            matching.append(device)
        else:
            fallback.append(device)

    return matching or fallback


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
    def __init__(
        self,
        mock: bool = True,
        port: str | None = None,
        baud: int = 115200,
        ack_timeout_s: float = 0.5,
        reconnect_interval_s: float = 1.0,
    ) -> None:
        self.mock = bool(mock)
        self.configured_port = port
        self.port = self._resolve_port(port)
        self.baud = baud
        self.ack_timeout_s = ack_timeout_s
        self.reconnect_interval_s = reconnect_interval_s
        self.backend = MockMotorBackend() if self.mock else None
        self.serial_port = None
        self._lock = threading.RLock()
        self._last_connect_attempt = float("-inf")
        self.last_drive = (0.0, 0.0)
        self.last_weeder = (0.0, 0.0)
        self.estop = False
        self.last_command_ack = False
        self.last_command_error = "Not connected to ESP32 yet."
        self.last_drive_ack = False
        self.last_drive_error = "No drive command sent yet."
        self.last_weeder_ack = False
        self.last_weeder_error = "No weeder command sent yet."
        self.last_estop_ack = False
        self.last_estop_error = "No emergency-stop command sent yet."
        self._telemetry = TelemetryFrame(19200, 0, 0, 0, 0, False, False, True)

    @staticmethod
    def _resolve_port(port: str | None) -> str | None:
        if port is None:
            return None
        normalized = str(port).strip()
        if not normalized or normalized.lower() == "auto":
            return MotorLink._detect_port() or None
        return normalized

    @staticmethod
    def _detect_port() -> str | None:
        candidates = _port_candidates()
        if not candidates:
            return None
        return candidates[0]

    @property
    def supports_weeder_output(self) -> bool:
        return self.mock

    @property
    def connected(self) -> bool:
        return self.mock or bool(self.serial_port is not None and getattr(self.serial_port, "is_open", True))

    def _open_serial(self) -> bool:
        if self.serial_port is not None and getattr(self.serial_port, "is_open", True):
            return True
        now = time.monotonic()
        if now - self._last_connect_attempt < self.reconnect_interval_s:
            return False
        self._last_connect_attempt = now

        if serial is None:
            self.last_command_error = "pyserial is required for hardware serial mode."
            return False

        self.port = self._resolve_port(self.configured_port)
        if self.port is None:
            self.last_command_error = "No serial port is configured or detected for the ESP32."
            return False

        try:
            self.serial_port = serial.Serial(
                self.port,
                self.baud,
                timeout=min(0.05, self.ack_timeout_s),
                write_timeout=max(0.1, self.ack_timeout_s),
            )
            self.last_command_error = ""
            return True
        except (OSError, ValueError) as exc:
            self.serial_port = None
            self.last_command_error = f"Could not open serial port {self.port}: {exc}"
            return False

    def _drop_serial(self) -> None:
        port = self.serial_port
        self.serial_port = None
        if port is not None:
            try:
                close = getattr(port, "close", None)
                if close is not None:
                    close()
            except OSError:
                pass

    def _emit_packet(self, prefix: str, *values: float | int) -> bool:
        if self.mock:
            self.last_command_ack = True
            self.last_command_error = ""
            return True
        if not self._open_serial():
            self.last_command_ack = False
            return False

        request_id = "@" + uuid.uuid4().hex
        packet = prefix + "," + ",".join(str(v) for v in values) + "," + request_id + "\n"
        try:
            encoded = packet.encode("utf-8")
            if self.serial_port.write(encoded) != len(encoded):
                raise OSError("Incomplete serial write")
            self.serial_port.flush()
            deadline = time.monotonic() + self.ack_timeout_s
            while time.monotonic() < deadline:
                text = self.serial_port.readline().decode("utf-8", errors="replace").strip()
                if text.startswith("T,"):
                    self._update_telemetry(text)
                elif text == f"ACK,{request_id},{prefix}":
                    self.last_command_ack = True
                    self.last_command_error = ""
                    return True
                elif text.startswith(f"ERR,{request_id},"):
                    self.last_command_ack = False
                    self.last_command_error = text.split(",", 2)[2]
                    return False
        except (OSError, ValueError) as exc:
            self._drop_serial()
            self.last_command_ack = False
            self.last_command_error = f"Serial communication failed: {exc}"
            return False

        self.last_command_ack = False
        self.last_command_error = f"ESP32 did not acknowledge {prefix} command."
        return False

    def send_drive(self, left: float, right: float) -> bool:
        with self._lock:
            left = float(left)
            right = float(right)
            if self.estop:
                left = 0.0
                right = 0.0
            if not all(math.isfinite(value) and abs(value) <= 1.0 for value in (left, right)):
                self.last_drive_ack = False
                self.last_drive_error = "Drive values must be finite and between -1 and 1."
                return False
            self.last_drive = (left, right)
            if self.mock and self.backend is not None:
                self.backend.estop = self.estop
                self.backend.apply_drive(left, right)
                self.last_command_ack = True
                self.last_command_error = ""
                self.last_drive_ack = True
                self.last_drive_error = ""
                return True
            ack = self._emit_packet("D", left, right)
            self.last_drive_ack = ack
            self.last_drive_error = self.last_command_error
            if not ack:
                self.estop = True
            return ack

    def send_weeder(self, rotate: float, lift: int) -> bool:
        with self._lock:
            rotate = float(rotate)
            lift = int(lift)
            if self.estop:
                rotate = 0.0
                lift = 0
            if not (math.isfinite(rotate) and -1.0 <= rotate <= 1.0 and lift in {-1, 0, 1}):
                self.last_weeder_ack = False
                self.last_weeder_error = "Weeder values are outside their supported ranges."
                return False
            self.last_weeder = (rotate, float(lift))
            if self.mock and self.backend is not None:
                self.backend.estop = self.estop
                self.backend.apply_weeder(rotate, lift)
                self.last_command_ack = True
                self.last_command_error = ""
                self.last_weeder_ack = True
                self.last_weeder_error = ""
                return True
            ack = self._emit_packet("W", rotate, lift)
            self.last_weeder_ack = ack
            self.last_weeder_error = self.last_command_error
            if not ack:
                self.estop = True
            return ack

    def _update_telemetry(self, text: str) -> None:
        try:
            parts = [float(value) for value in text.split(",")[1:]]
            if len(parts) < 8:
                return
            self._telemetry = TelemetryFrame(
                vbat_mv=int(parts[0]),
                left_ma=int(parts[1]),
                right_ma=int(parts[2]),
                tool_ma=int(parts[3]),
                uptime_ms=int(parts[4]),
                estop=bool(int(parts[5])),
                lim_up=bool(int(parts[6])),
                lim_dn=bool(int(parts[7])),
            )
        except (ValueError, OverflowError):
            return

    def read_telemetry(self) -> TelemetryFrame:
        with self._lock:
            if self.mock and self.backend is not None:
                self.backend.estop = self.estop
                return self.backend.telemetry()
            if self.serial_port is not None and self.serial_port.is_open:
                try:
                    while True:
                        line = self.serial_port.readline()
                        if not line:
                            break
                        text = line.decode("utf-8", errors="ignore").strip()
                        if text.startswith("T,"):
                            self._update_telemetry(text)
                            break
                except (OSError, ValueError) as exc:
                    self._drop_serial()
                    self.estop = True
                    self.last_command_ack = False
                    self.last_command_error = f"Serial telemetry read failed: {exc}"
            return self._telemetry

    def stop(self) -> bool:
        with self._lock:
            self.estop = True
            ack = self._emit_packet("E", 1)
            self.last_estop_ack = ack
            self.last_estop_error = self.last_command_error
            self.last_drive = (0.0, 0.0)
            self.last_weeder = (0.0, 0.0)
            if self.mock and self.backend is not None:
                self.backend.estop = True
                self.backend.apply_drive(0.0, 0.0)
                self.backend.apply_weeder(0.0, 0)
            return ack

    def clear_estop(self) -> bool:
        with self._lock:
            ack = self._emit_packet("E", 0)
            self.last_estop_ack = ack
            self.last_estop_error = self.last_command_error
            if not ack:
                self.estop = True
                return False
            self.estop = False
            if self.mock and self.backend is not None:
                self.backend.estop = False
                self.backend.apply_drive(0.0, 0.0)
                self.backend.apply_weeder(0.0, 0)
            return True

    def close(self) -> None:
        with self._lock:
            self._drop_serial()
