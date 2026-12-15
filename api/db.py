"""Persistence layer for the FizMatMod API.

Default backend is SQLite (stdlib ``sqlite3``) so the project runs fully offline
with zero external services. If ``DATABASE_URL`` is set to a PostgreSQL DSN and
the ``psycopg`` driver is importable, the same schema is used on PostgreSQL.
"""
from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "fizmatmod.db"

SCHEMA_SQLITE = [
    "CREATE TABLE IF NOT EXISTS simulations (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP, config TEXT NOT NULL, result TEXT)",
    "CREATE TABLE IF NOT EXISTS calibration_runs (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP, config TEXT NOT NULL, result TEXT)",
    "CREATE TABLE IF NOT EXISTS adapter_snapshots (id INTEGER PRIMARY KEY AUTOINCREMENT, adapter TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP, payload TEXT NOT NULL)",
]
SCHEMA_POSTGRES = [
    "CREATE TABLE IF NOT EXISTS simulations (id SERIAL PRIMARY KEY, name TEXT, created_at TIMESTAMPTZ DEFAULT now(), config JSONB NOT NULL, result JSONB)",
    "CREATE TABLE IF NOT EXISTS calibration_runs (id SERIAL PRIMARY KEY, name TEXT, created_at TIMESTAMPTZ DEFAULT now(), config JSONB NOT NULL, result JSONB)",
    "CREATE TABLE IF NOT EXISTS adapter_snapshots (id SERIAL PRIMARY KEY, adapter TEXT NOT NULL, created_at TIMESTAMPTZ DEFAULT now(), payload JSONB NOT NULL)",
]


class Database:
    """Thin wrapper over SQLite (default) or PostgreSQL."""

    def __init__(self, url=None):
        self.url = url or os.environ.get("DATABASE_URL") or f"sqlite:///{DEFAULT_DB}"
        self.kind = "sqlite" if self.url.startswith("sqlite:///") else "postgres"
        self._conn = None
        if self.kind == "sqlite":
            path = Path(self.url[len("sqlite:///"):])
            path.parent.mkdir(parents=True, exist_ok=True)
            self._conn = sqlite3.connect(str(path), check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
        else:
            try:
                import psycopg  # type: ignore
            except ImportError as exc:
                raise RuntimeError("DATABASE_URL points at PostgreSQL but psycopg is not installed; use sqlite instead") from exc
            self._conn = psycopg.connect(self.url, autocommit=True)
        self._init_schema()

    def _init_schema(self):
        if self.kind == "sqlite":
            for stmt in SCHEMA_SQLITE:
                self._conn.execute(stmt)
            self._conn.commit()
        else:
            for stmt in SCHEMA_POSTGRES:
                self._conn.execute(stmt)

    # ---------------------------------------------------------- helpers
    def _rows_to_dicts(self, rows):
        out = []
        for r in rows:
            d = dict(r)
            for k, v in list(d.items()):
                if isinstance(v, str) and k in ("config", "result", "payload"):
                    try:
                        d[k] = json.loads(v)
                    except Exception:
                        pass
            out.append(d)
        return out

    # ----------------------------------------------------------- API
    def save_simulation(self, name, config, result):
        if self.kind == "sqlite":
            cur = self._conn.execute(
                "INSERT INTO simulations (name, config, result) VALUES (?, ?, ?)",
                (name, json.dumps(config), json.dumps(result) if result is not None else None),
            )
            self._conn.commit()
            return cur.lastrowid
        self._conn.execute(
            "INSERT INTO simulations (name, config, result) VALUES (%s, %s::jsonb, %s::jsonb)",
            (name, json.dumps(config), json.dumps(result) if result is not None else None),
        )
        return None

    def list_simulations(self, limit=50):
        if self.kind == "sqlite":
            rows = self._conn.execute("SELECT * FROM simulations ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        else:
            rows = self._conn.execute("SELECT * FROM simulations ORDER BY id DESC LIMIT %s", (limit,)).fetchall()
        return self._rows_to_dicts(rows)

    def save_calibration(self, name, config, result):
        if self.kind == "sqlite":
            cur = self._conn.execute(
                "INSERT INTO calibration_runs (name, config, result) VALUES (?, ?, ?)",
                (name, json.dumps(config), json.dumps(result) if result is not None else None),
            )
            self._conn.commit()
            return cur.lastrowid
        self._conn.execute(
            "INSERT INTO calibration_runs (name, config, result) VALUES (%s, %s::jsonb, %s::jsonb)",
            (name, json.dumps(config), json.dumps(result) if result is not None else None),
        )
        return None

    def list_calibrations(self, limit=50):
        if self.kind == "sqlite":
            rows = self._conn.execute("SELECT * FROM calibration_runs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        else:
            rows = self._conn.execute("SELECT * FROM calibration_runs ORDER BY id DESC LIMIT %s", (limit,)).fetchall()
        return self._rows_to_dicts(rows)

    def save_adapter_snapshot(self, adapter, payload):
        if self.kind == "sqlite":
            cur = self._conn.execute(
                "INSERT INTO adapter_snapshots (adapter, payload) VALUES (?, ?)",
                (adapter, json.dumps(payload)),
            )
            self._conn.commit()
            return cur.lastrowid
        self._conn.execute(
            "INSERT INTO adapter_snapshots (adapter, payload) VALUES (%s, %s::jsonb)",
            (adapter, json.dumps(payload)),
        )
        return None

    def list_adapter_snapshots(self, adapter=None, limit=20):
        if self.kind == "sqlite":
            if adapter:
                rows = self._conn.execute("SELECT * FROM adapter_snapshots WHERE adapter=? ORDER BY id DESC LIMIT ?", (adapter, limit)).fetchall()
            else:
                rows = self._conn.execute("SELECT * FROM adapter_snapshots ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        else:
            if adapter:
                rows = self._conn.execute("SELECT * FROM adapter_snapshots WHERE adapter=%s ORDER BY id DESC LIMIT %s", (adapter, limit)).fetchall()
            else:
                rows = self._conn.execute("SELECT * FROM adapter_snapshots ORDER BY id DESC LIMIT %s", (limit,)).fetchall()
        return self._rows_to_dicts(rows)

    def close(self):
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception:
                pass
