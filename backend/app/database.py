"""SQLite storage layer (stdlib sqlite3 - no ORM dependency).

Stores validated telemetry readings. Cumulative energy (energy_kwh) is stored
as reported by the meter; interval/delta energy must be computed by consumers
- never treat cumulative values as per-interval consumption.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Optional

_SCHEMA = """
CREATE TABLE IF NOT EXISTS readings (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id        TEXT NOT NULL,
    received_at      TEXT NOT NULL,
    device_timestamp TEXT,
    schema_version   TEXT,
    firmware_version TEXT,
    meter_driver     TEXT,
    measurement_status TEXT,
    voltage          REAL,
    current          REAL,
    real_power_w     REAL,
    apparent_power_va REAL,
    power_factor     REAL,
    frequency_hz     REAL,
    energy_kwh       REAL,
    raw_json         TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_readings_device_time
    ON readings(device_id, received_at);

CREATE TABLE IF NOT EXISTS device_status (
    device_id   TEXT PRIMARY KEY,
    status      TEXT NOT NULL,
    payload     TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
"""


def _db_path(database_url: str) -> Path:
    """Resolve a sqlite:/// URL to a filesystem path."""
    if database_url.startswith("sqlite:///"):
        return Path(database_url[len("sqlite:///"):])
    if database_url.startswith("sqlite://"):
        return Path(database_url[len("sqlite://"):])
    raise ValueError(f"Unsupported DATABASE_URL scheme: {database_url!r}")


class Database:
    def __init__(self, database_url: str):
        self._path = _db_path(database_url)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self._path))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(_SCHEMA)

    # ------------------------------------------------------------------
    # Writes
    # ------------------------------------------------------------------
    def insert_reading(self, payload: dict) -> int:
        ts = payload.get("timestamp")
        with self._connect() as conn:
            cur = conn.execute(
                """INSERT INTO readings
                   (device_id, received_at, device_timestamp, schema_version,
                    firmware_version, meter_driver, measurement_status,
                    voltage, current, real_power_w, apparent_power_va,
                    power_factor, frequency_hz, energy_kwh, raw_json)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    payload["device_id"],
                    datetime.now(timezone.utc).isoformat(),
                    ts,
                    payload.get("schema_version"),
                    payload.get("firmware_version"),
                    payload.get("meter_driver"),
                    payload.get("measurement_status", "ok"),
                    payload.get("voltage"),
                    payload.get("current"),
                    payload.get("real_power"),
                    payload.get("apparent_power"),
                    payload.get("power_factor"),
                    payload.get("frequency"),
                    payload.get("energy_kwh"),
                    json.dumps(payload),
                ),
            )
            return int(cur.lastrowid)

    def upsert_device_status(self, payload: dict) -> None:
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO device_status (device_id, status, payload, updated_at)
                   VALUES (?,?,?,?)
                   ON CONFLICT(device_id) DO UPDATE SET
                       status=excluded.status,
                       payload=excluded.payload,
                       updated_at=excluded.updated_at""",
                (
                    payload["device_id"],
                    payload.get("status", "unknown"),
                    json.dumps(payload),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )

    # ------------------------------------------------------------------
    # Reads
    # ------------------------------------------------------------------
    def latest_reading(self, device_id: Optional[str] = None) -> Optional[dict]:
        sql = "SELECT * FROM readings"
        params: tuple = ()
        if device_id:
            sql += " WHERE device_id = ?"
            params = (device_id,)
        sql += " ORDER BY id DESC LIMIT 1"
        with self._connect() as conn:
            row = conn.execute(sql, params).fetchone()
        return dict(row) if row else None

    def list_devices(self) -> list[dict]:
        with self._connect() as conn:
            status_rows = conn.execute(
                "SELECT * FROM device_status ORDER BY device_id"
            ).fetchall()
            reading_rows = conn.execute(
                """SELECT device_id, MAX(received_at) AS last_seen
                   FROM readings GROUP BY device_id"""
            ).fetchall()
        devices = {r["device_id"]: dict(r) for r in status_rows}
        for r in reading_rows:
            d = devices.setdefault(r["device_id"], {"device_id": r["device_id"]})
            d["last_seen"] = r["last_seen"]
        return list(devices.values())

    def fetch_readings(
        self,
        device_id: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> list[dict]:
        """Return stored readings oldest-first (for ML pipelines)."""
        sql = "SELECT * FROM readings"
        params: list = []
        if device_id:
            sql += " WHERE device_id = ?"
            params.append(device_id)
        sql += " ORDER BY received_at ASC, id ASC"
        if limit:
            sql += " LIMIT ?"
            params.append(limit)
        with self._connect() as conn:
            return [dict(r) for r in conn.execute(sql, params).fetchall()]

    def latest_readings(
        self,
        device_id: Optional[str] = None,
        limit: int = 500,
    ) -> list[dict]:
        """Return the most recent `limit` readings, oldest-first."""
        sql = "SELECT * FROM readings"
        params: list = []
        if device_id:
            sql += " WHERE device_id = ?"
            params.append(device_id)
        sql += " ORDER BY received_at DESC, id DESC LIMIT ?"
        params.append(limit)
        with self._connect() as conn:
            rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
        rows.reverse()
        return rows

    def summary(
        self,
        device_id: str,
        window_start: Optional[str] = None,
        window_end: Optional[str] = None,
    ) -> dict:
        sql = """
            SELECT COUNT(*) AS n,
                   AVG(voltage) AS avg_voltage,
                   AVG(current) AS avg_current,
                   AVG(real_power_w) AS avg_real_power_w,
                   AVG(apparent_power_va) AS avg_apparent_power_va,
                   AVG(power_factor) AS avg_power_factor,
                   AVG(frequency_hz) AS avg_frequency_hz,
                   MIN(received_at) AS window_start,
                   MAX(received_at) AS window_end
            FROM readings WHERE device_id = ?
        """
        params: list = [device_id]
        if window_start:
            sql += " AND received_at >= ?"
            params.append(window_start)
        if window_end:
            sql += " AND received_at <= ?"
            params.append(window_end)

        with self._connect() as conn:
            agg = conn.execute(sql, params).fetchone()
            first = conn.execute(
                "SELECT energy_kwh FROM readings WHERE device_id = ? "
                "AND energy_kwh IS NOT NULL ORDER BY id ASC LIMIT 1",
                (device_id,),
            ).fetchone()
            last = conn.execute(
                "SELECT energy_kwh FROM readings WHERE device_id = ? "
                "AND energy_kwh IS NOT NULL ORDER BY id DESC LIMIT 1",
                (device_id,),
            ).fetchone()

        result = dict(agg) if agg else {"n": 0}
        if first and last and first["energy_kwh"] is not None \
                and last["energy_kwh"] is not None:
            result["energy_delta_kwh"] = last["energy_kwh"] - first["energy_kwh"]
        else:
            result["energy_delta_kwh"] = None
        result["device_id"] = device_id
        return result


_db: Optional[Database] = None


def get_db(database_url: str) -> Database:
    global _db
    if _db is None or getattr(_db, "_path", None) != _db_path(database_url):
        _db = Database(database_url)
    return _db
