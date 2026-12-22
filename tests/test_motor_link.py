import math
import time

from rover.motor_link import MotorLink


def test_motor_link_serial_sends_drive_commands(monkeypatch):
    calls = {}

    class FakeSerial:
        def __init__(self, port, baudrate, timeout=None, write_timeout=None):
            calls["port"] = port
            calls["baudrate"] = baudrate
            self._written = b""
            self._responses = []

        def write(self, data):
            self._written += data
            calls["last_write"] = self._written
            request_id = data.decode().strip().split(",")[-1]
            self._responses.append(f"ACK,{request_id},D\n".encode())
            return len(data)

        def flush(self):
            pass

        def readline(self):
            if self._responses:
                return self._responses.pop(0)
            return b""

        @property
        def is_open(self):
            return True

    import rover.motor_link as motor_link_module

    monkeypatch.setattr(motor_link_module, "serial", type("SerialModule", (), {"Serial": FakeSerial}))

    link = MotorLink(mock=False, port="COM3", baud=115200, ack_timeout_s=0.01)
    ack = link.send_drive(0.5, -0.25)

    assert ack is True
    assert calls["port"] == "COM3"
    assert calls["baudrate"] == 115200
    assert b"D,0.5,-0.25" in calls["last_write"]
    assert link.last_command_ack is True


def test_motor_link_reports_missing_ack(monkeypatch):
    class FakeSerial:
        def __init__(self, port, baudrate, timeout=None, write_timeout=None):
            self.port = port
            self.baudrate = baudrate
            self._responses = []

        def write(self, data):
            return len(data)

        def flush(self):
            pass

        def readline(self):
            return b""

        @property
        def is_open(self):
            return True

    import rover.motor_link as motor_link_module

    monkeypatch.setattr(motor_link_module, "serial", type("SerialModule", (), {"Serial": FakeSerial}))

    link = MotorLink(mock=False, port="COM3", baud=115200, ack_timeout_s=0.01)
    ack = link.send_drive(0.4, 0.2)

    assert ack is False
    assert link.last_command_ack is False
    assert "ESP32 did not acknowledge" in link.last_command_error


def test_motor_link_ignores_ack_for_a_different_command(monkeypatch):
    class FakeSerial:
        def __init__(self, port, baudrate, timeout=None, write_timeout=None):
            self._responses = []

        def write(self, data):
            request_id = data.decode().strip().split(",")[-1]
            self._responses.extend([
                f"ACK,{request_id},W\n".encode(),
                f"ACK,{request_id},D\n".encode(),
            ])
            return len(data)

        def flush(self):
            pass

        def readline(self):
            if self._responses:
                return self._responses.pop(0)
            return b""

        @property
        def is_open(self):
            return True

    import rover.motor_link as motor_link_module

    monkeypatch.setattr(motor_link_module, "serial", type("SerialModule", (), {"Serial": FakeSerial}))

    link = MotorLink(mock=False, port="COM3", baud=115200)

    assert link.send_drive(0.4, 0.2) is True
    assert link.last_drive_ack is True


def test_motor_link_auto_detects_esp32_port(monkeypatch):
    class FakeSerial:
        def __init__(self, port, baudrate, timeout=None, write_timeout=None):
            self.port = port
            self.baudrate = baudrate
            self._responses = [b"ACK\n"]

        def write(self, data):
            return len(data)

        def flush(self):
            pass

        def readline(self):
            if self._responses:
                return self._responses.pop(0)
            return b""

        @property
        def is_open(self):
            return True

    class FakePort:
        def __init__(self, device, description="USB Serial Device"):
            self.device = device
            self.description = description
            self.manufacturer = "Silicon Labs"

    import rover.motor_link as motor_link_module

    monkeypatch.setattr(motor_link_module, "serial", type("SerialModule", (), {"Serial": FakeSerial, "tools": type("Tools", (), {"list_ports": type("ListPorts", (), {"comports": staticmethod(lambda: [FakePort("COM3", "CP210x USB to UART Bridge")])})})}))

    link = MotorLink(mock=False, port="auto", baud=115200)
    assert link.port == "COM3"
    assert link.last_command_ack is False


def test_motor_link_tracks_drive_nack_separately_from_weeder_ack(monkeypatch):
    class FakeSerial:
        def __init__(self, port, baudrate, timeout=None, write_timeout=None):
            self._responses = []

        def write(self, data):
            command = data.decode().strip().split(",")
            request_id = command[-1]
            if command[0] == "D":
                self._responses.append(f"ERR,{request_id},NACK drive\n".encode())
            else:
                self._responses.append(f"ACK,{request_id},W\n".encode())
            return len(data)

        def flush(self):
            pass

        def readline(self):
            return self._responses.pop(0)

    import rover.motor_link as motor_link_module

    monkeypatch.setattr(motor_link_module, "serial", type("SerialModule", (), {"Serial": FakeSerial}))

    link = MotorLink(mock=False, port="COM3", baud=115200)

    assert link.send_drive(1.0, 1.0) is False
    assert link.last_drive_ack is False
    assert link.last_drive_error == "NACK drive"
    assert link.send_weeder(0.0, 0) is True
    assert link.last_weeder_ack is True


def test_motor_link_reconnects_after_a_temporary_port_failure(monkeypatch):
    calls = {"attempts": 0}

    class FakeSerial:
        def __init__(self, port, baudrate, timeout=None, write_timeout=None):
            calls["attempts"] += 1
            if calls["attempts"] == 1:
                raise OSError("port busy")
            self._responses = []

        def write(self, data):
            request_id = data.decode().strip().split(",")[-1]
            command = data.decode().split(",", 1)[0]
            self._responses.append(f"ACK,{request_id},{command}\n".encode())
            return len(data)

        def flush(self):
            pass

        def readline(self):
            if self._responses:
                return self._responses.pop(0)
            return b""

        @property
        def is_open(self):
            return True

    import rover.motor_link as motor_link_module

    monkeypatch.setattr(motor_link_module, "serial", type("SerialModule", (), {"Serial": FakeSerial}))

    link = MotorLink(
        mock=False,
        port="COM3",
        baud=115200,
        ack_timeout_s=0.01,
        reconnect_interval_s=0.01,
    )
    assert link.send_drive(0.4, 0.2) is False
    time.sleep(0.02)

    assert link.clear_estop() is True
    assert calls["attempts"] == 2
    assert link.send_drive(0.4, 0.2) is True


def test_motor_link_rejects_non_finite_mock_commands():
    link = MotorLink(mock=True)

    assert link.send_drive(math.inf, 0.0) is False
    assert "finite" in link.last_drive_error


def test_hardware_mode_cannot_open_a_port_under_pytest():
    link = MotorLink(mock=False, port="COM3", baud=115200)

    assert link.send_drive(0.5, 0.5) is False
    assert link.serial_port is None
    assert "pyserial is required" in link.last_drive_error


def test_motor_link_mock_false_reports_hardware_failure_without_crashing(monkeypatch):
    class FailingSerial:
        def __init__(self, port, baudrate, timeout=None, write_timeout=None):
            raise OSError(f"Serial port {port} not available")

    import rover.motor_link as motor_link_module

    monkeypatch.setattr(motor_link_module, "serial", type("SerialModule", (), {"Serial": FailingSerial}))

    link = MotorLink(mock=False, port="COM3", baud=115200)
    assert link.send_drive(0.5, 0.5) is False
    assert "Serial port COM3 not available" in link.last_drive_error
