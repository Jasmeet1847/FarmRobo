from __future__ import annotations


class Sensors:
    def __init__(self, enabled: bool = False) -> None:
        self.enabled = enabled

    def poll(self) -> dict[str, object]:
        return {"enabled": self.enabled, "soil": []}
