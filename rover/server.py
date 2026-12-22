from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from starlette.concurrency import run_in_threadpool

from rover.config import RoverConfig, load_config
from rover.supervisor import Supervisor


async def _control_loop(supervisor: Supervisor, command_hz: int) -> None:
    interval = 1.0 / command_hz
    last_tick = time.monotonic()
    while True:
        started = time.monotonic()
        dt = max(0.0, started - last_tick)
        await run_in_threadpool(supervisor.tick, dt)
        last_tick = started
        await asyncio.sleep(max(0.0, interval - (time.monotonic() - started)))


def create_app(cfg: RoverConfig) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        supervisor = await run_in_threadpool(Supervisor, cfg)
        app.state.supervisor = supervisor
        control_task = asyncio.create_task(_control_loop(supervisor, cfg.serial.command_hz))
        try:
            yield
        finally:
            try:
                control_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await control_task
            finally:
                await run_in_threadpool(supervisor.close)

    app = FastAPI(title="FieldRover", lifespan=lifespan)

    dashboard_path = Path(__file__).resolve().parent.parent / "web" / "index.html"
    index_html = dashboard_path.read_text(encoding="utf-8")

    @app.get("/")
    async def dashboard() -> HTMLResponse:
        return HTMLResponse(index_html)

    @app.get("/api/status")
    async def status(request: Request) -> dict[str, object]:
        return await run_in_threadpool(request.app.state.supervisor.snapshot)

    @app.get("/api/history")
    async def history(request: Request) -> dict[str, object]:
        supervisor = request.app.state.supervisor
        return await run_in_threadpool(supervisor.telemetry_store.history, 50)

    @app.post("/api/estop")
    async def estop(request: Request) -> dict[str, object]:
        supervisor = request.app.state.supervisor
        ack = await run_in_threadpool(supervisor.set_estop, True)
        prompt = supervisor.motor_link.last_estop_error
        status = await run_in_threadpool(supervisor.snapshot)
        return {"ok": ack, "command": "estop", "ack": ack, "prompt": prompt, "status": status}

    @app.post("/api/estop/clear")
    async def estop_clear(request: Request) -> dict[str, object]:
        supervisor = request.app.state.supervisor
        ack = await run_in_threadpool(supervisor.set_estop, False)
        prompt = supervisor.motor_link.last_estop_error
        status = await run_in_threadpool(supervisor.snapshot)
        return {"ok": ack, "command": "estop_clear", "ack": ack, "prompt": prompt, "status": status}

    @app.post("/api/weeder/stow")
    async def weeder_stow(request: Request) -> dict[str, object]:
        supervisor = request.app.state.supervisor
        await run_in_threadpool(supervisor.set_manual_hold, True)
        status = await run_in_threadpool(supervisor.snapshot)
        ack = bool(status["esp32"]["ack"])
        return {"ok": ack, "command": "weeder_stow", "ack": ack, "prompt": status["esp32"]["prompt"], "status": status}

    @app.post("/api/weeder/auto")
    async def weeder_auto(request: Request) -> dict[str, object]:
        supervisor = request.app.state.supervisor
        armed, prompt = await run_in_threadpool(supervisor.arm_weeder)
        status = await run_in_threadpool(supervisor.snapshot)
        return {
            "ok": armed,
            "command": "weeder_arm",
            "ack": armed,
            "prompt": prompt or status["esp32"]["prompt"],
            "status": status,
        }

    @app.post("/api/weeder/clear-fault")
    async def clear_fault(request: Request) -> dict[str, object]:
        supervisor = request.app.state.supervisor
        await run_in_threadpool(supervisor.clear_weeder_fault)
        return {"status": "cleared", "state": (await run_in_threadpool(supervisor.snapshot))["weeder"]}

    @app.websocket("/ws/teleop")
    async def ws_teleop(websocket: WebSocket) -> None:
        await websocket.accept()
        supervisor = websocket.app.state.supervisor
        try:
            while True:
                try:
                    message = await websocket.receive_json()
                except ValueError:
                    await websocket.send_json({"ok": False, "error": "Message must contain valid JSON."})
                    continue
                if not isinstance(message, dict):
                    await websocket.send_json({"ok": False, "error": "Expected a JSON object."})
                    continue

                linear = message.get("linear", 0.0)
                angular = message.get("angular", 0.0)
                if isinstance(message.get("command"), dict):
                    payload = message["command"]
                    if "linear" in payload:
                        linear = payload.get("linear", linear)
                    if "angular" in payload:
                        angular = payload.get("angular", angular)

                try:
                    linear = float(linear)
                    angular = float(angular)
                except (TypeError, ValueError):
                    await websocket.send_json({"ok": False, "error": "Command values must be numeric."})
                    continue

                try:
                    await run_in_threadpool(supervisor.apply_teleop, linear, angular)
                except ValueError as exc:
                    await websocket.send_json({"ok": False, "error": str(exc)})
                    continue
                status = await run_in_threadpool(supervisor.tick, 0.0)
                ack = bool(status.get("esp32", {}).get("ack", False))
                prompt = status.get("esp32", {}).get("prompt", "")
                await websocket.send_json({
                    "ok": True,
                    "ack": ack,
                    "prompt": prompt,
                    "status": status,
                })
        except WebSocketDisconnect:
            await run_in_threadpool(supervisor.apply_teleop, 0.0, 0.0)
            await run_in_threadpool(supervisor.tick, 0.0)
            return

    return app


_DEFAULT_CONFIG = Path(__file__).resolve().parent.parent / "config" / "rover.yaml"
app = create_app(load_config(_DEFAULT_CONFIG))
