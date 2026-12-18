"""Versioned REST API routes."""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query, Request

from ..database import Database, get_db
from ..models.schemas import DeviceInfo, EnergySummary
from ..models import ml_schemas
from ..ml import anomalies as ml_anomalies
from ..ml import data_pipeline, demo_data, forecasting, recommendations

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


@router.get("/energy/timeseries")
def energy_timeseries(
    request: Request,
    device_id: Optional[str] = Query(default=None),
    limit: int = Query(default=500, ge=1, le=5000),
):
    """Recent telemetry rows for charting (oldest-first, capped at `limit`).

    Returns only stored readings - gaps in time are real gaps, the frontend
    must render them as gaps, not interpolate or zero-fill.
    """
    db = _get_db(request)
    rows = db.latest_readings(device_id=device_id, limit=limit)
    out = []
    for r in rows:
        out.append({
            "timestamp": r.get("received_at"),
            "voltage": r.get("voltage"),
            "current": r.get("current"),
            "real_power_w": r.get("real_power_w"),
            "apparent_power_va": r.get("apparent_power_va"),
            "power_factor": r.get("power_factor"),
            "frequency_hz": r.get("frequency_hz"),
            "energy_kwh": r.get("energy_kwh"),
            "measurement_status": r.get("measurement_status"),
        })
    return {"device_id": device_id, "count": len(out), "points": out}


# ---------------------------------------------------------------------------
# Phase 3 - ML / energy intelligence endpoints
# ---------------------------------------------------------------------------

def _settings(request: Request):
    return request.app.state.settings


def _hourly(request: Request, device_id: Optional[str]):
    """Build the cleaned hourly series + report for a device."""
    db = _get_db(request)
    settings = _settings(request)
    hourly, rep = data_pipeline.build_hourly_series(db, device_id=device_id)
    return hourly, rep, db, settings


@router.get("/ml/readiness", response_model=ml_schemas.ReadinessResponse)
def ml_readiness(
    request: Request,
    device_id: Optional[str] = Query(default=None),
):
    """Data-readiness status: how much usable hourly history exists."""
    hourly, rep, db, settings = _hourly(request, device_id)
    span_h = 0.0
    if rep.first_ts and rep.last_ts:
        try:
            span_h = (pd.Timestamp(rep.last_ts) - pd.Timestamp(rep.first_ts)
                      ).total_seconds() / 3600
        except Exception:
            span_h = 0.0
    last = db.latest_reading(device_id)
    last_reading_at = None
    telemetry_age = None
    if last and last.get("received_at"):
        try:
            last_reading_at = last["received_at"]
            ts = pd.Timestamp(last_reading_at)
            telemetry_age = round(
                (pd.Timestamp.now(tz="UTC") - ts).total_seconds(), 1)
        except Exception:
            pass
    return ml_schemas.ReadinessResponse(
        device_id=device_id,
        raw_readings=rep.n_raw,
        hourly_buckets=rep.n_hours_with_data,
        hours_missing=rep.n_hours_missing,
        coverage_ratio=round(rep.coverage_ratio, 4),
        last_received_at=rep.last_ts,
        last_reading_at=last_reading_at,
        telemetry_age_seconds=telemetry_age,
        hours_remaining_baseline=max(
            0, forecasting.MIN_HOURS_BASELINE - rep.n_hours_with_data),
        hours_remaining_model=max(
            0, settings.ml_min_hours_model - rep.n_hours_with_data),
        data_span_hours=round(span_h, 2),
        sufficient_for_baseline=rep.n_hours_with_data
        >= forecasting.MIN_HOURS_BASELINE,
        sufficient_for_model=settings.ml_min_hours_model,
        ready_for_ml_model=rep.n_hours_with_data >= settings.ml_min_hours_model,
        notes=rep.notes,
    )


@router.get("/ml/forecast", response_model=ml_schemas.ForecastResponse)
def ml_forecast(
    request: Request,
    device_id: Optional[str] = Query(default=None),
    horizon: int = Query(default=24, ge=1, le=168),
    retrain: bool = Query(default=True),
):
    """Next-N-hours energy forecast. Returns status=insufficient_data with
    an honest note when history is too short - never fabricated points."""
    hourly, rep, db, settings = _hourly(request, device_id)
    res = forecasting.forecast(
        hourly, horizon=horizon,
        model_dir=settings.ml_model_dir,
        device_id=device_id or "all",
        retrain=retrain)
    res.available_hours = rep.n_hours_with_data
    return res


@router.get("/ml/anomalies", response_model=ml_schemas.AnomalyListResponse)
def ml_anomalies_endpoint(
    request: Request,
    device_id: Optional[str] = Query(default=None),
    hours: int = Query(default=168, ge=1, le=24 * 365),
):
    """Anomaly list over the last `hours` of hourly buckets."""
    hourly, rep, db, settings = _hourly(request, device_id)
    if not hourly.empty:
        cutoff = hourly.index[-1] - pd.Timedelta(hours=hours)
        hourly = hourly[hourly.index >= cutoff]
    last = db.latest_reading(device_id)
    last_ts = None
    if last and last.get("received_at"):
        try:
            last_ts = pd.Timestamp(last["received_at"]).to_pydatetime()
        except Exception:
            last_ts = None
    found = ml_anomalies.detect_anomalies(
        hourly, last_received_at=last_ts,
        stale_seconds=settings.ml_stale_seconds)
    items = [a.to_dict() for a in found]
    return ml_schemas.AnomalyListResponse(
        count=len(items),
        communication_issues=sum(1 for a in items
                                if a["is_communication_issue"]),
        energy_anomalies=sum(1 for a in items
                             if not a["is_communication_issue"]),
        anomalies=items,
    )


@router.get("/ml/insights", response_model=ml_schemas.InsightsResponse)
def ml_insights(
    request: Request,
    device_id: Optional[str] = Query(default=None),
):
    """Rule-based energy insights/recommendations."""
    hourly, rep, db, settings = _hourly(request, device_id)
    last = db.latest_reading(device_id)
    last_ts = None
    if last and last.get("received_at"):
        try:
            last_ts = pd.Timestamp(last["received_at"]).to_pydatetime()
        except Exception:
            last_ts = None
    anoms = [a.to_dict() for a in ml_anomalies.detect_anomalies(
        hourly, last_received_at=last_ts,
        stale_seconds=settings.ml_stale_seconds)]
    items = recommendations.generate_insights(
        hourly, anoms, price_per_kwh=settings.energy_price_per_kwh)
    return ml_schemas.InsightsResponse(count=len(items), insights=items)


@router.get("/ml/model", response_model=ml_schemas.ModelPerformance)
def ml_model(request: Request,
             device_id: Optional[str] = Query(default="all")):
    """Trained-model performance on the held-out chronological test split."""
    settings = _settings(request)
    hourly, rep, db, _ = _hourly(request, None if device_id == "all"
                                 else device_id)
    dev = device_id or "all"
    metrics_path = (Path(settings.ml_model_dir)
                    / f"energy_forecast_{dev}_metrics.json")
    artifact = (Path(settings.ml_model_dir)
                / f"energy_forecast_{dev}.joblib")
    if metrics_path.exists():
        data = json.loads(metrics_path.read_text())
        return ml_schemas.ModelPerformance(
            available=True, model=data.get("model"),
            trained_at=data.get("trained_at"), metrics=data,
            artifact_path=str(artifact))
    return ml_schemas.ModelPerformance(
        available=False,
        note=(f"No trained model for {dev!r}. Models train automatically "
              "when >= "
              f"{settings.ml_min_hours_model} hourly buckets exist; call "
              "/ml/forecast to trigger training."))


# ---------------------------------------------------------------------------
# Demo mode - ISOLATED synthetic dataset. Never touches the database.
# Every response is labelled data_source="synthetic_demo".
# ---------------------------------------------------------------------------

def _demo_hourly():
    return demo_data.generate_demo_hourly()


@router.get("/ml/demo/readiness")
def ml_demo_readiness():
    return demo_data.demo_readiness()


@router.get("/ml/demo/forecast", response_model=ml_schemas.ForecastResponse)
def ml_demo_forecast(
    request: Request,
    horizon: int = Query(default=24, ge=1, le=168),
):
    hourly = _demo_hourly()
    res = forecasting.forecast(
        hourly, horizon=horizon,
        model_dir=_settings(request).ml_model_dir,
        device_id=demo_data.DEMO_DEVICE, retrain=True, persist=False,
        data_source=demo_data.DATA_SOURCE)
    res.available_hours = len(hourly)
    res.notes.insert(0, "SYNTHETIC DEMONSTRATION DATA — metrics describe "
                        "the generator, not real consumption.")
    return res


@router.get("/ml/demo/anomalies",
            response_model=ml_schemas.AnomalyListResponse)
def ml_demo_anomalies(hours: int = Query(default=168, ge=1, le=24 * 365)):
    hourly = _demo_hourly()
    cutoff = hourly.index[-1] - pd.Timedelta(hours=hours)
    hourly = hourly[hourly.index >= cutoff]
    # last bucket == now -> never stale in demo
    last_ts = hourly.index[-1].to_pydatetime()
    found = ml_anomalies.detect_anomalies(
        hourly, last_received_at=last_ts, now=last_ts)
    items = [{**a.to_dict(), "data_source": demo_data.DATA_SOURCE}
             for a in found]
    return {"data_source": demo_data.DATA_SOURCE,
            "count": len(items),
            "communication_issues": sum(1 for a in items
                                        if a["is_communication_issue"]),
            "energy_anomalies": sum(1 for a in items
                                    if not a["is_communication_issue"]),
            "anomalies": items}


@router.get("/ml/demo/insights", response_model=ml_schemas.InsightsResponse)
def ml_demo_insights():
    hourly = _demo_hourly()
    last_ts = hourly.index[-1].to_pydatetime()
    found = ml_anomalies.detect_anomalies(
        hourly, last_received_at=last_ts, now=last_ts)
    anoms = [a.to_dict() for a in found]
    items = recommendations.generate_insights(
        hourly, anoms, price_per_kwh=None)
    for i in items:
        i["data_source"] = demo_data.DATA_SOURCE
    return {"data_source": demo_data.DATA_SOURCE,
            "count": len(items), "insights": items}


@router.get("/ml/demo/model", response_model=ml_schemas.ModelPerformance)
def ml_demo_model(request: Request):
    hourly = _demo_hourly()
    metrics = forecasting.train_model(
        hourly, _settings(request).ml_model_dir,
        device_id=demo_data.DEMO_DEVICE, persist=False)
    metrics.pop("_model", None)
    return ml_schemas.ModelPerformance(
        available=True, model=metrics.get("model"),
        trained_at=metrics.get("trained_at"),
        metrics={**metrics, "data_source": demo_data.DATA_SOURCE,
                 "note": "Synthetic demonstration data — NOT real-world "
                         "accuracy."},
        artifact_path=None)
