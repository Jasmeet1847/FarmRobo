from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class SerialConfig:
    port: str
    baud: int
    command_hz: int
    mock: bool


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


def _coerce_serial(raw: dict[str, Any]) -> SerialConfig:
    _require_known_keys(raw, {"port", "baud", "command_hz", "mock"}, "serial")
    return SerialConfig(
        port=str(raw["port"]),
        baud=int(raw["baud"]),
        command_hz=int(raw["command_hz"]),
        mock=bool(raw["mock"]),
    )


def _coerce_drive(raw: dict[str, Any]) -> DriveConfig:
    _require_known_keys(raw, {"max_linear", "max_angular", "deadband", "slew_rate", "invert_left", "invert_right"}, "drive")
    return DriveConfig(
        max_linear=float(raw["max_linear"]),
        max_angular=float(raw["max_angular"]),
        deadband=float(raw["deadband"]),
        slew_rate=float(raw["slew_rate"]),
        invert_left=bool(raw["invert_left"]),
        invert_right=bool(raw["invert_right"]),
    )


def _coerce_weeder(raw: dict[str, Any]) -> WeederConfig:
    _require_known_keys(raw, {"enabled", "work_speed", "min_work_speed", "max_work_angular", "lift_travel_s", "jam_current_ma", "jam_debounce_s", "jam_reverse_s", "jam_retry_limit"}, "weeder")
    return WeederConfig(
        enabled=bool(raw["enabled"]),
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
        enabled=bool(raw["enabled"]),
        poll_interval_s=float(raw["poll_interval_s"]),
        mock=bool(raw["mock"]),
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
        serial=_coerce_serial(raw["serial"]),
        drive=_coerce_drive(raw["drive"]),
        weeder=_coerce_weeder(raw["weeder"]),
        coverage=_coerce_coverage(raw["coverage"]),
        sensors=_coerce_sensors(raw["sensors"]),
        telemetry=_coerce_telemetry(raw["telemetry"]),
        server=_coerce_server(raw["server"]),
    )

    tool_limit = cfg.coverage.row_spacing_m - 2 * cfg.coverage.crop_safe_margin_m
    if cfg.coverage.tool_width_m > tool_limit:
        raise ValueError(
            "coverage.tool_width_m exceeds the effective row gap after crop margin: "
            f"{cfg.coverage.tool_width_m} > {tool_limit}"
        )

    return cfg
