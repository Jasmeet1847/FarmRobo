from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from rover.config import WeederConfig


class WeederState(Enum):
    STOWED = "STOWED"
    LOWERING = "LOWERING"
    WORKING = "WORKING"
    RAISING = "RAISING"
    CLEARING_JAM = "CLEARING_JAM"
    FAULT = "FAULT"


@dataclass(frozen=True)
class WeederInputs:
    forward: float
    angular: float
    tool_current_ma: float | None
    limit_up: bool | None
    limit_down: bool | None
    estop: bool
    inhibit: bool
    armed: bool = False


@dataclass(frozen=True)
class WeederCommand:
    state: WeederState
    rotate: float
    lift: int


class WeederController:
    def __init__(self, cfg: WeederConfig):
        self.cfg = cfg
        self.state = WeederState.STOWED
        self.lift_timer = 0.0
        self.jam_counter = 0.0
        self.reverse_timer = 0.0
        self.retry_count = 0

    def clear_fault(self) -> None:
        if self.state == WeederState.FAULT:
            self.state = WeederState.STOWED
            self.retry_count = 0
            self.jam_counter = 0.0
            self.reverse_timer = 0.0
            self.lift_timer = 0.0

    def _blocked(self, inputs: WeederInputs) -> bool:
        if not self.cfg.enabled:
            return True
        if inputs.estop:
            return True
        if inputs.inhibit:
            return True
        if inputs.forward < 0.0:
            return True
        if inputs.forward < self.cfg.min_work_speed:
            return True
        if abs(inputs.angular) > self.cfg.max_work_angular:
            return True
        return False

    def update(self, inputs: WeederInputs, dt: float) -> WeederCommand:
        if self.state == WeederState.FAULT:
            return WeederCommand(state=self.state, rotate=0.0, lift=0)

        if not self.cfg.enabled or inputs.estop or not inputs.armed:
            self.state = WeederState.STOWED
            self.lift_timer = 0.0
            self.jam_counter = 0.0
            self.reverse_timer = 0.0
            return WeederCommand(state=self.state, rotate=0.0, lift=0)

        blocked = self._blocked(inputs)
        if blocked:
            if self.state != WeederState.RAISING:
                self.state = WeederState.RAISING
                self.lift_timer = 0.0
            self.lift_timer += dt
            if self._limit_hit(inputs.limit_up, is_upper=True) or (
                inputs.limit_up is None and self.lift_timer >= self.cfg.lift_travel_s
            ):
                self.state = WeederState.STOWED
                self.lift_timer = 0.0
            return WeederCommand(
                state=self.state,
                rotate=0.0,
                lift=1,
            )

        if self.state == WeederState.CLEARING_JAM:
            self.reverse_timer -= dt
            if self.reverse_timer <= 0.0:
                if self.retry_count >= self.cfg.jam_retry_limit:
                    self.state = WeederState.FAULT
                    return WeederCommand(state=self.state, rotate=0.0, lift=1)
                self.state = WeederState.LOWERING
                self.lift_timer = 0.0
                self.jam_counter = 0.0
                self.reverse_timer = 0.0
            return WeederCommand(state=self.state, rotate=-self.cfg.work_speed, lift=0)

        if self.state == WeederState.STOWED:
            self.state = WeederState.LOWERING
            self.lift_timer = 0.0

        if self.state == WeederState.LOWERING:
            self.lift_timer += dt
            if self._limit_hit(inputs.limit_down, is_upper=False) or (
                inputs.limit_down is None and self.lift_timer >= self.cfg.lift_travel_s
            ):
                self.state = WeederState.WORKING
                self.lift_timer = 0.0
            return WeederCommand(state=self.state, rotate=self.cfg.work_speed, lift=-1)

        if self.state == WeederState.WORKING:
            if inputs.tool_current_ma is not None:
                if inputs.tool_current_ma >= self.cfg.jam_current_ma:
                    self.jam_counter += dt
                else:
                    self.jam_counter = max(0.0, self.jam_counter - dt)
                if self.jam_counter >= self.cfg.jam_debounce_s:
                    self.retry_count += 1
                    self.jam_counter = 0.0
                    if self.retry_count > self.cfg.jam_retry_limit:
                        self.state = WeederState.FAULT
                        return WeederCommand(state=self.state, rotate=0.0, lift=1)
                    self.state = WeederState.CLEARING_JAM
                    self.reverse_timer = self.cfg.jam_reverse_s
                    return WeederCommand(state=self.state, rotate=-self.cfg.work_speed, lift=0)
            return WeederCommand(state=self.state, rotate=self.cfg.work_speed, lift=0)

        if self.state == WeederState.RAISING:
            self.lift_timer += dt
            if self._limit_hit(inputs.limit_up, is_upper=True) or (
                inputs.limit_up is None and self.lift_timer >= self.cfg.lift_travel_s
            ):
                self.state = WeederState.STOWED
                self.lift_timer = 0.0
            return WeederCommand(state=self.state, rotate=0.0, lift=1)

        return WeederCommand(state=self.state, rotate=0.0, lift=0)

    @staticmethod
    def _limit_hit(limit_state: bool | None, is_upper: bool) -> bool:
        if limit_state is None:
            return False
        if is_upper:
            return limit_state is True
        return limit_state is True
