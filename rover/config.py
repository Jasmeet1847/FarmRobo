from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

FIRMWARE_WATCHDOG_TIMEOUT_S = 1.5


@dataclass(frozen=True)
class SerialConfig:
    port: str
    baud: int
    command_hz: int
    mock: bool
    ack_timeout_s: float
    reconnect_interval_s: float
    teleop_timeout_s: float
    watchdog_timeout_s: float


@dataclass(frozen=True)
class DriveConfig:
    max_linear: float
    max_angular: float
    deadband: float
    slew_rate: float
    invert_left: bool
    invert_right: bool


@dataclass(frozen=True)
class WeederConfig:
    enabled: bool
    output_configured: bool
    work_speed: float
    min_work_speed: float
    max_work_angular: float
    lift_travel_s: float
    jam_current_ma: float
    jam_debounce_s: float
    jam_reverse_s: float
    jam_retry_limit: int


@dataclass(frozen=True)
class CoverageConfig:
    row_spacing_m: float
    tool_width_m: float
    target_speed_mps: float
    crop_safe_margin_m: float


@dataclass(frozen=True)
class SensorsConfig:
    enabled: bool
    poll_interval_s: float
    mock: bool
    soil_probes: list[int]
    dht22_pin: int


@dataclass(frozen=True)
class TelemetryConfig:
    db_path: str
    retain_days: int


@dataclass(frozen=True)
class ServerConfig:
    host: str
    port: int
    auth_token: str


@dataclass(frozen=True)
class RoverConfig:
    serial: SerialConfig
    drive: DriveConfig
    weeder: WeederConfig
    coverage: CoverageConfig
    sensors: SensorsConfig
    telemetry: TelemetryConfig
    server: ServerConfig


def _require_known_keys(data: dict[str, Any], allowed: set[str], location: str) -> None:
    unknown = set(data) - allowed
    if unknown:
        unknown_list = ", ".join(sorted(unknown))
        raise ValueError(f"Unknown key(s) in {location}: {unknown_list}")


def _require_mapping(value: Any, location: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(f"{location} must be a mapping")
    return value


def _coerce_bool(value: Any, location: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{location} must be a boolean")
    return value


def _coerce_serial(raw: dict[str, Any]) -> SerialConfig:
    _require_known_keys(
        raw,
        {
            "port",
            "baud",
            "command_hz",
            "mock",
            "ack_timeout_s",
            "reconnect_interval_s",
            "teleop_timeout_s",
            "watchdog_timeout_s",
        },
        "serial",
    )
    return SerialConfig(
        port=str(raw["port"]),
        baud=int(raw["baud"]),
        command_hz=int(raw["command_hz"]),
        mock=_coerce_bool(raw["mock"], "serial.mock"),
        ack_timeout_s=float(raw["ack_timeout_s"]),
        reconnect_interval_s=float(raw["reconnect_interval_s"]),
        teleop_timeout_s=float(raw["teleop_timeout_s"]),
        watchdog_timeout_s=float(raw["watchdog_timeout_s"]),
    )


def _coerce_drive(raw: dict[str, Any]) -> DriveConfig:
    _require_known_keys(raw, {"max_linear", "max_angular", "deadband", "slew_rate", "invert_left", "invert_right"}, "drive")
    return DriveConfig(
        max_linear=float(raw["max_linear"]),
        max_angular=float(raw["max_angular"]),
        deadband=float(raw["deadband"]),
        slew_rate=float(raw["slew_rate"]),
        invert_left=_coerce_bool(raw["invert_left"], "drive.invert_left"),
        invert_right=_coerce_bool(raw["invert_right"], "drive.invert_right"),
    )


def _coerce_weeder(raw: dict[str, Any]) -> WeederConfig:
    _require_known_keys(raw, {"enabled", "output_configured", "work_speed", "min_work_speed", "max_work_angular", "lift_travel_s", "jam_current_ma", "jam_debounce_s", "jam_reverse_s", "jam_retry_limit"}, "weeder")
    return WeederConfig(
        enabled=_coerce_bool(raw["enabled"], "weeder.enabled"),
        output_configured=_coerce_bool(raw["output_configured"], "weeder.output_configured"),
        work_speed=float(raw["work_speed"]),
        min_work_speed=float(raw["min_work_speed"]),
        max_work_angular=float(raw["max_work_angular"]),
        lift_travel_s=float(raw["lift_travel_s"]),
        jam_current_ma=float(raw["jam_current_ma"]),
        jam_debounce_s=float(raw["jam_debounce_s"]),
        jam_reverse_s=float(raw["jam_reverse_s"]),
        jam_retry_limit=int(raw["jam_retry_limit"]),
    )


def _coerce_coverage(raw: dict[str, Any]) -> CoverageConfig:
    _require_known_keys(raw, {"row_spacing_m", "tool_width_m", "target_speed_mps", "crop_safe_margin_m"}, "coverage")
    return CoverageConfig(
        row_spacing_m=float(raw["row_spacing_m"]),
        tool_width_m=float(raw["tool_width_m"]),
        target_speed_mps=float(raw["target_speed_mps"]),
        crop_safe_margin_m=float(raw["crop_safe_margin_m"]),
    )


def _coerce_sensors(raw: dict[str, Any]) -> SensorsConfig:
    _require_known_keys(raw, {"enabled", "poll_interval_s", "mock", "soil_probes", "dht22_pin"}, "sensors")
    return SensorsConfig(
        enabled=_coerce_bool(raw["enabled"], "sensors.enabled"),
        poll_interval_s=float(raw["poll_interval_s"]),
        mock=_coerce_bool(raw["mock"], "sensors.mock"),
        soil_probes=[int(v) for v in raw["soil_probes"]],
        dht22_pin=int(raw["dht22_pin"]),
    )


def _coerce_telemetry(raw: dict[str, Any]) -> TelemetryConfig:
    _require_known_keys(raw, {"db_path", "retain_days"}, "telemetry")
    return TelemetryConfig(
        db_path=str(raw["db_path"]),
        retain_days=int(raw["retain_days"]),
    )


def _coerce_server(raw: dict[str, Any]) -> ServerConfig:
    _require_known_keys(raw, {"host", "port", "auth_token"}, "server")
    return ServerConfig(
        host=str(raw["host"]),
        port=int(raw["port"]),
        auth_token=str(raw["auth_token"]),
    )


def load_config(path: str | Path) -> RoverConfig:
    config_path = Path(path)
    with config_path.open("r", encoding="utf-8") as file:
        raw = yaml.safe_load(file) or {}

    if not isinstance(raw, dict):
        raise ValueError("Top-level YAML config must be a mapping")

    _require_known_keys(raw, {"serial", "drive", "weeder", "coverage", "sensors", "telemetry", "server"}, "root")

    cfg = RoverConfig(
        serial=_coerce_serial(_require_mapping(raw["serial"], "serial")),
        drive=_coerce_drive(_require_mapping(raw["drive"], "drive")),
        weeder=_coerce_weeder(_require_mapping(raw["weeder"], "weeder")),
        coverage=_coerce_coverage(_require_mapping(raw["coverage"], "coverage")),
        sensors=_coerce_sensors(_require_mapping(raw["sensors"], "sensors")),
        telemetry=_coerce_telemetry(_require_mapping(raw["telemetry"], "telemetry")),
        server=_coerce_server(_require_mapping(raw["server"], "server")),
    )

    numeric_values = (
        cfg.serial.baud,
        cfg.serial.command_hz,
        cfg.serial.ack_timeout_s,
        cfg.serial.reconnect_interval_s,
        cfg.serial.teleop_timeout_s,
        cfg.serial.watchdog_timeout_s,
        cfg.drive.max_linear,
        cfg.drive.max_angular,
        cfg.drive.deadband,
        cfg.drive.slew_rate,
        cfg.weeder.work_speed,
        cfg.weeder.min_work_speed,
        cfg.weeder.max_work_angular,
        cfg.weeder.lift_travel_s,
        cfg.weeder.jam_current_ma,
        cfg.weeder.jam_debounce_s,
        cfg.weeder.jam_reverse_s,
        cfg.weeder.jam_retry_limit,
        cfg.coverage.row_spacing_m,
        cfg.coverage.tool_width_m,
        cfg.coverage.target_speed_mps,
        cfg.coverage.crop_safe_margin_m,
        cfg.sensors.poll_interval_s,
        cfg.telemetry.retain_days,
        cfg.server.port,
    )
    if not all(math.isfinite(value) for value in numeric_values):
        raise ValueError("Configuration numeric values must be finite")

    if not cfg.serial.port.strip():
        raise ValueError("serial.port must not be empty")
    if not 1200 <= cfg.serial.baud <= 2_000_000:
        raise ValueError("serial.baud must be between 1200 and 2000000")
    if not 1 <= cfg.serial.command_hz <= 100:
        raise ValueError("serial.command_hz must be between 1 and 100")
    if not 0 < cfg.serial.ack_timeout_s <= 5:
        raise ValueError("serial.ack_timeout_s must be greater than 0 and at most 5 seconds")
    if not 0 < cfg.serial.reconnect_interval_s <= 60:
        raise ValueError("serial.reconnect_interval_s must be greater than 0 and at most 60 seconds")
    if not 0 < cfg.serial.teleop_timeout_s <= 10:
        raise ValueError("serial.teleop_timeout_s must be greater than 0 and at most 10 seconds")
    if cfg.serial.watchdog_timeout_s <= cfg.serial.teleop_timeout_s + 1 / cfg.serial.command_hz:
        raise ValueError("serial.watchdog_timeout_s must exceed teleop_timeout_s plus one command interval")
    if cfg.serial.ack_timeout_s >= cfg.serial.watchdog_timeout_s:
        raise ValueError("serial.ack_timeout_s must be shorter than watchdog_timeout_s")
    if not math.isclose(cfg.serial.watchdog_timeout_s, FIRMWARE_WATCHDOG_TIMEOUT_S):
        raise ValueError(
            "serial.watchdog_timeout_s must match the firmware COMMAND_TIMEOUT_MS value (1.5 seconds)"
        )

    if not 0 < cfg.drive.max_linear <= 1:
        raise ValueError("drive.max_linear must be greater than 0 and at most 1")
    if not 0 < cfg.drive.max_angular <= 1:
        raise ValueError("drive.max_angular must be greater than 0 and at most 1")
    if not 0 <= cfg.drive.deadband < 1:
        raise ValueError("drive.deadband must be between 0 and 1")
    if cfg.drive.deadband >= min(cfg.drive.max_linear, cfg.drive.max_angular):
        raise ValueError("drive.deadband must be lower than both configured drive limits")
    if not 0 < cfg.drive.slew_rate <= 10:
        raise ValueError("drive.slew_rate must be greater than 0 and at most 10")

    if not 0 < cfg.weeder.work_speed <= 1:
        raise ValueError("weeder.work_speed must be greater than 0 and at most 1")
    if not 0 <= cfg.weeder.min_work_speed <= cfg.weeder.work_speed:
        raise ValueError("weeder.min_work_speed must be between 0 and work_speed")
    if not 0 <= cfg.weeder.max_work_angular <= 1:
        raise ValueError("weeder.max_work_angular must be between 0 and 1")
    if not 0 < cfg.weeder.lift_travel_s <= 120:
        raise ValueError("weeder.lift_travel_s must be greater than 0 and at most 120 seconds")
    if cfg.weeder.jam_current_ma <= 0:
        raise ValueError("weeder.jam_current_ma must be greater than 0")
    if cfg.weeder.jam_debounce_s <= 0 or cfg.weeder.jam_reverse_s <= 0:
        raise ValueError("weeder jam debounce and reverse durations must be greater than 0")
    if not 0 <= cfg.weeder.jam_retry_limit <= 20:
        raise ValueError("weeder.jam_retry_limit must be between 0 and 20")

    if cfg.coverage.row_spacing_m <= 0 or cfg.coverage.tool_width_m <= 0:
        raise ValueError("coverage row spacing and tool width must be greater than 0")
    if cfg.coverage.target_speed_mps <= 0 or cfg.coverage.crop_safe_margin_m < 0:
        raise ValueError("coverage target speed must be positive and crop safe margin cannot be negative")
    tool_limit = cfg.coverage.row_spacing_m - 2 * cfg.coverage.crop_safe_margin_m
    if cfg.coverage.tool_width_m > tool_limit:
        raise ValueError(
            "coverage.tool_width_m exceeds the effective row gap after crop margin: "
            f"{cfg.coverage.tool_width_m} > {tool_limit}"
        )

    if cfg.sensors.poll_interval_s <= 0:
        raise ValueError("sensors.poll_interval_s must be greater than 0")
    if not cfg.telemetry.db_path.strip() or cfg.telemetry.retain_days <= 0:
        raise ValueError("telemetry.db_path must be non-empty and retain_days must be positive")
    if not cfg.server.host.strip() or not 1 <= cfg.server.port <= 65535:
        raise ValueError("server.host must be non-empty and server.port must be between 1 and 65535")

    return cfg
