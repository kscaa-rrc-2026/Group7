from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd


def initialize_v3_store(path: str | Path) -> Path:
    database_path = Path(path)
    database_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(database_path) as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS plan_versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                version_name TEXT NOT NULL,
                version_type TEXT NOT NULL,
                as_of_date TEXT NOT NULL,
                horizon_months INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'draft',
                owner TEXT,
                source TEXT NOT NULL DEFAULT 'register uploads',
                notes TEXT,
                created_at TEXT NOT NULL,
                approved_at TEXT,
                frozen_at TEXT,
                locked INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS governance_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                version_name TEXT NOT NULL,
                event_type TEXT NOT NULL,
                actor TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        existing_columns = {row[1] for row in connection.execute("PRAGMA table_info(plan_versions)").fetchall()}
        migrations = {
            "source": "ALTER TABLE plan_versions ADD COLUMN source TEXT NOT NULL DEFAULT 'register uploads'",
            "frozen_at": "ALTER TABLE plan_versions ADD COLUMN frozen_at TEXT",
            "locked": "ALTER TABLE plan_versions ADD COLUMN locked INTEGER NOT NULL DEFAULT 0",
        }
        for column, statement in migrations.items():
            if column not in existing_columns:
                connection.execute(statement)
    return database_path


def save_plan_version(
    path: str | Path,
    version_name: str,
    version_type: str,
    as_of_date: date,
    horizon_months: int,
    status: str = "draft",
    owner: str = "CFO",
    source: str = "register uploads",
    notes: str = "",
) -> int:
    database_path = initialize_v3_store(path)
    created_at = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(database_path) as connection:
        cursor = connection.execute(
            "INSERT INTO plan_versions (version_name, version_type, as_of_date, horizon_months, status, owner, source, notes, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (version_name, version_type, as_of_date.isoformat(), int(horizon_months), status, owner, source, notes, created_at),
        )
        return int(cursor.lastrowid)


def list_plan_versions(path: str | Path) -> pd.DataFrame:
    database_path = initialize_v3_store(path)
    with sqlite3.connect(database_path) as connection:
        return pd.read_sql_query("SELECT * FROM plan_versions ORDER BY created_at DESC", connection)


def approve_plan_version(path: str | Path, version_id: int, actor: str = "CFO") -> None:
    database_path = initialize_v3_store(path)
    timestamp = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(database_path) as connection:
        connection.execute("UPDATE plan_versions SET status = 'approved', approved_at = ?, owner = ? WHERE id = ? AND locked = 0", (timestamp, actor, int(version_id)))
        connection.execute("INSERT INTO governance_events (version_name, event_type, actor, payload_json, created_at) SELECT version_name, 'plan_approved', ?, ?, ? FROM plan_versions WHERE id = ?", (actor, json.dumps({"version_id": version_id}), timestamp, int(version_id)))


def freeze_plan_version(path: str | Path, version_id: int, actor: str = "CFO") -> None:
    database_path = initialize_v3_store(path)
    timestamp = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(database_path) as connection:
        connection.execute("UPDATE plan_versions SET locked = 1, frozen_at = ?, status = 'frozen' WHERE id = ?", (timestamp, int(version_id)))
        connection.execute("INSERT INTO governance_events (version_name, event_type, actor, payload_json, created_at) SELECT version_name, 'plan_frozen', ?, ?, ? FROM plan_versions WHERE id = ?", (actor, json.dumps({"version_id": version_id}), timestamp, int(version_id)))


def record_governance_event(path: str | Path, version_name: str, event_type: str, actor: str, payload: dict[str, object]) -> None:
    database_path = initialize_v3_store(path)
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            "INSERT INTO governance_events (version_name, event_type, actor, payload_json, created_at) VALUES (?, ?, ?, ?, ?)",
            (version_name, event_type, actor, json.dumps(payload, default=str), datetime.now(timezone.utc).isoformat()),
        )
