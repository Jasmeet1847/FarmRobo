from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any


class TelemetryStore:
    def __init__(self, db_path: str):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._connect()
        self._initialize()

    def _connect(self) -> None:
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row

    def _initialize(self) -> None:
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
        self.conn.execute(
            "INSERT INTO readings(source, payload, created_at) VALUES(?, ?, ?)",
            (source, repr(payload), __import__("time").time()),
        )
        self.conn.commit()

    def record_event(self, event: str, detail: str | None = None) -> None:
        self.conn.execute(
            "INSERT INTO events(event, detail, created_at) VALUES(?, ?, ?)",
            (event, detail, __import__("time").time()),
        )
        self.conn.commit()

    def history(self, limit: int = 50) -> dict[str, list[dict[str, Any]]]:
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
                {"source": row["source"], "payload": eval(row["payload"], {"__builtins__": {}}, {}), "created_at": row["created_at"]}
                for row in readings
            ],
            "events": [
                {"event": row["event"], "detail": row["detail"], "created_at": row["created_at"]}
                for row in events
            ],
        }
