from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse

from rover.config import RoverConfig
from rover.supervisor import Supervisor


def create_app(cfg: RoverConfig) -> FastAPI:
    app = FastAPI(title="FieldRover")
    supervisor = Supervisor(cfg)

    dashboard_path = Path(__file__).resolve().parent.parent / "web" / "index.html"
    index_html = dashboard_path.read_text(encoding="utf-8")

    @app.get("/")
    async def dashboard() -> HTMLResponse:
        return HTMLResponse(index_html)

    @app.get("/api/status")
    async def status() -> dict[str, object]:
        return supervisor.snapshot()

    @app.get("/api/history")
    async def history() -> dict[str, object]:
        return supervisor.telemetry_store.history(limit=50)

    @app.post("/api/estop")
    async def estop() -> dict[str, str]:
        supervisor.set_estop(True)
        return {"status": "estop"}

    @app.post("/api/estop/clear")
    async def estop_clear() -> dict[str, str]:
        supervisor.set_estop(False)
        return {"status": "clear"}

    @app.post("/api/weeder/stow")
    async def weeder_stow() -> dict[str, str]:
        supervisor.set_manual_hold(True)
        return {"status": "stowed"}

    @app.post("/api/weeder/auto")
    async def weeder_auto() -> dict[str, str]:
        supervisor.set_manual_hold(False)
        return {"status": "automatic"}

    @app.post("/api/weeder/clear-fault")
    async def clear_fault() -> dict[str, str]:
        supervisor.weeder_controller.clear_fault()
        return {"status": "cleared"}

    @app.websocket("/ws/teleop")
    async def ws_teleop(websocket: WebSocket) -> None:
        await websocket.accept()
        try:
            while True:
                message = await websocket.receive_json()
                linear = float(message.get("linear", 0.0))
                angular = float(message.get("angular", 0.0))
                supervisor.apply_teleop(linear, angular)
                await websocket.send_json({"ok": True})
        except WebSocketDisconnect:
            return

    return app
