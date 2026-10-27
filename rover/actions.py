from __future__ import annotations


class IrrigationAction:
    def __init__(self) -> None:
        self.enabled = False

    def toggle(self, enabled: bool) -> None:
        self.enabled = enabled
