import json
from dataclasses import replace

from fastapi.testclient import TestClient

from rover.config import load_config
from rover.server import create_app


def mocked_config(tmp_path):
    cfg = load_config("config/rover.yaml")
    return replace(
        cfg,
        serial=replace(cfg.serial, mock=True),
        telemetry=replace(cfg.telemetry, db_path=str(tmp_path / "telemetry.sqlite")),
    )


def test_status_and_explicit_weeder_arm_are_available_in_mock_mode(tmp_path):
    with TestClient(create_app(mocked_config(tmp_path))) as client:
        status = client.get("/api/status").json()
        assert status["esp32"]["mock"] is True
        assert status["weeder"]["armed"] is False
        assert status["weeder"]["rotate"] == 0.0

        response = client.post("/api/weeder/auto").json()
        assert response["ok"] is True
        assert response["command"] == "weeder_arm"
        assert response["status"]["weeder"]["armed"] is True


def test_websocket_rejects_non_finite_teleop_in_mock_mode(tmp_path):
    with TestClient(create_app(mocked_config(tmp_path))) as client:
        with client.websocket_connect("/ws/teleop") as websocket:
            websocket.send_text('{"linear":NaN,"angular":0}')
            response = json.loads(websocket.receive_text())

    assert response["ok"] is False
    assert "finite" in response["error"]
