from __future__ import annotations

import ast
import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any


class TelemetryStore:
    def __init__(self, db_path: str):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._connect()
        self._initialize()

    def _connect(self) -> None:
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row

    def _initialize(self) -> None:
        with self._lock:
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS readings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    created_at REAL NOT NULL
                )
                """
            )
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event TEXT NOT NULL,
                    detail TEXT,
                    created_at REAL NOT NULL
                )
                """
            )
            self.conn.commit()

    def record_reading(self, source: str, payload: dict[str, Any]) -> None:
        serialized = json.dumps(payload, allow_nan=False, separators=(",", ":"), sort_keys=True)
        with self._lock:
            self.conn.execute(
                "INSERT INTO readings(source, payload, created_at) VALUES(?, ?, ?)",
                (source, serialized, time.time()),
            )
            self.conn.commit()

    def record_event(self, event: str, detail: str | None = None) -> None:
        with self._lock:
            self.conn.execute(
                "INSERT INTO events(event, detail, created_at) VALUES(?, ?, ?)",
                (event, detail, time.time()),
            )
            self.conn.commit()

    @staticmethod
    def _decode_payload(payload: str) -> dict[str, Any]:
        def reject_constant(constant: str) -> None:
            raise ValueError(f"Invalid JSON numeric constant: {constant}")

        try:
            value = json.loads(payload, parse_constant=reject_constant)
        except json.JSONDecodeError:
            try:
                value = ast.literal_eval(payload)
            except (SyntaxError, ValueError) as exc:
                raise ValueError("Stored telemetry payload is neither valid JSON nor a legacy literal") from exc
        if not isinstance(value, dict):
            raise ValueError("Stored telemetry payload must be a mapping")
        return value

    def history(self, limit: int = 50) -> dict[str, list[dict[str, Any]]]:
        with self._lock:
            readings = self.conn.execute(
                "SELECT source, payload, created_at FROM readings ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            events = self.conn.execute(
                "SELECT event, detail, created_at FROM events ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return {
            "readings": [
                {"source": row["source"], "payload": self._decode_payload(row["payload"]), "created_at": row["created_at"]}
                for row in readings
            ],
            "events": [
                {"event": row["event"], "detail": row["detail"], "created_at": row["created_at"]}
                for row in events
            ],
        }

    def close(self) -> None:
        with self._lock:
            self.conn.close()
