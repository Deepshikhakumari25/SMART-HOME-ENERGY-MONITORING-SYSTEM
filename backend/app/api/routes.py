"""Versioned REST API routes."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from ..database import Database, get_db
from ..models.schemas import DeviceInfo, EnergySummary

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1")


def _get_db(request: Request) -> Database:
    settings = request.app.state.settings
    return get_db(settings.database_url)


def _row_to_device(row: dict) -> DeviceInfo:
    last_seen = row.get("last_seen") or row.get("updated_at")
    if isinstance(last_seen, str):
        try:
            last_seen = datetime.fromisoformat(last_seen)
        except ValueError:
            last_seen = None
    return DeviceInfo(
        device_id=row["device_id"],
        device_name=row.get("device_name"),
        last_seen=last_seen,
        status=row.get("status", "unknown"),
    )


@router.get("/devices", response_model=list[DeviceInfo])
def list_devices(db: Database = Depends(_get_db)):
    """List known devices and their last-seen timestamps."""
    return [_row_to_device(r) for r in db.list_devices()]


@router.get("/energy/latest")
def latest_energy(
    device_id: Optional[str] = Query(default=None),
    db: Database = Depends(_get_db),
):
    """Return the most recent stored telemetry reading.

    NOTE: returns null/empty until telemetry has actually been ingested via
    MQTT (or inserted directly). It never fabricates data.
    """
    row = db.latest_reading(device_id)
    if row is None:
        return {"detail": "no readings stored yet", "reading": None}
    return {"reading": row}


@router.get("/energy/summary", response_model=EnergySummary)
def energy_summary(
    device_id: str = Query(..., description="Device identifier"),
    window_start: Optional[datetime] = Query(default=None),
    window_end: Optional[datetime] = Query(default=None),
    db: Database = Depends(_get_db),
):
    """Aggregate statistics over stored readings for a device."""
    ws = window_start.isoformat() if window_start else None
    we = window_end.isoformat() if window_end else None
    result = db.summary(device_id, ws, we)

    if result.get("sample_count", result.get("n", 0)) == 0:
        raise HTTPException(status_code=404,
                            detail=f"no readings for device {device_id!r}")

    return EnergySummary(
        device_id=device_id,
        sample_count=result.get("n", 0),
        window_start=result.get("window_start"),
        window_end=result.get("window_end"),
        avg_voltage=result.get("avg_voltage"),
        avg_current=result.get("avg_current"),
        avg_real_power_w=result.get("avg_real_power_w"),
        avg_apparent_power_va=result.get("avg_apparent_power_va"),
        avg_power_factor=result.get("avg_power_factor"),
        avg_frequency_hz=result.get("avg_frequency_hz"),
        energy_delta_kwh=result.get("energy_delta_kwh"),
    )
