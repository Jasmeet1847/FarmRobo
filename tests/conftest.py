import pytest

import rover.motor_link as motor_link_module


@pytest.fixture(autouse=True)
def disable_physical_serial(monkeypatch):
    monkeypatch.setattr(motor_link_module, "serial", None)
