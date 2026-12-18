"""API tests for Phase 3 ML endpoints."""

import json
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _insert(db_path, device_id, ts, power_w):
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        """INSERT INTO readings
           (device_id, received_at, device_timestamp, schema_version,
            firmware_version, meter_driver, measurement_status,
            voltage, current, real_power_w, apparent_power_va,
            power_factor, frequency_hz, energy_kwh, raw_json)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (device_id, ts.isoformat(), ts.isoformat(), "1.0", "t", "sim",
         "ok", 230.0, 1.0, power_w, power_w * 1.1, 0.9, 50.0, 1.0,
         json.dumps({"device_id": device_id})))
    conn.commit()
    conn.close()


@pytest.fixture()
def client(tmp_path):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path}/test.db",
        mqtt_enabled=False,
        influx_enabled=False,
        ml_model_dir=str(tmp_path / "models"),
    )
    app = create_app(settings)
    with TestClient(app) as c:
        yield c


def _seed_hourly(db_path, hours=30, device_id="dev-1"):
    """Insert `hours` hourly-spaced readings ending now."""
    now = datetime.now(timezone.utc).replace(minute=0, second=0,
                                             microsecond=0)
    for i in range(hours):
        _insert(db_path, device_id, now - timedelta(hours=hours - i),
                400.0 + 50.0 * (i % 5))


def test_readiness_empty(client):
    r = client.get("/api/v1/ml/readiness")
    assert r.status_code == 200
    body = r.json()
    assert body["raw_readings"] == 0
    assert body["ready_for_ml_model"] is False


def test_forecast_insufficient(client):
    r = client.get("/api/v1/ml/forecast")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "insufficient_data"
    assert body["points"] == []
    assert body["available_hours"] == 0


def test_forecast_baseline_with_data(client):
    db_path = client.app.state.settings.database_url.replace(
        "sqlite:///", "")
    _seed_hourly(db_path, hours=60)
    r = client.get("/api/v1/ml/forecast", params={"horizon": 12})
    assert r.status_code == 200
    body = r.json()
    # 60 hourly buckets -> above baseline min (48), below model min (336)
    assert body["status"] == "ok"
    assert body["model_used"] == "seasonal_naive"
    assert len(body["points"]) == 12


def test_forecast_ml_path(client):
    db_path = client.app.state.settings.database_url.replace(
        "sqlite:///", "")
    _seed_hourly(db_path, hours=400)
    r = client.get("/api/v1/ml/forecast", params={"horizon": 24})
    body = r.json()
    assert body["status"] == "ok"
    assert body["model_used"] == "hgb"
    assert body["metrics"] is not None
    assert "mae" in body["metrics"]
    # model endpoint now reports performance
    m = client.get("/api/v1/ml/model").json()
    assert m["available"] is True
    assert m["metrics"]["test"]["n"] > 0


def test_anomalies_endpoint(client):
    db_path = client.app.state.settings.database_url.replace(
        "sqlite:///", "")
    now = datetime.now(timezone.utc).replace(minute=0, second=0,
                                             microsecond=0)
    # 72 hourly readings, last one spiked 10x -> high consumption anomaly
    for i in range(72):
        power = 400.0 if i < 71 else 4000.0
        _insert(db_path, "dev-1", now - timedelta(hours=72 - i), power)
    r = client.get("/api/v1/ml/anomalies")
    assert r.status_code == 200
    body = r.json()
    assert body["count"] >= 1
    types = {a["type"] for a in body["anomalies"]}
    assert "high_consumption" in types


def test_anomalies_stale_telemetry_flagged(client):
    db_path = client.app.state.settings.database_url.replace(
        "sqlite:///", "")
    old = datetime.now(timezone.utc) - timedelta(hours=2)
    _insert(db_path, "dev-1", old, 400.0)
    r = client.get("/api/v1/ml/anomalies")
    body = r.json()
    comm = [a for a in body["anomalies"] if a["is_communication_issue"]]
    assert len(comm) == 1
    assert comm[0]["type"] == "stale_telemetry"


def test_insights_endpoint(client):
    db_path = client.app.state.settings.database_url.replace(
        "sqlite:///", "")
    _seed_hourly(db_path, hours=60)
    r = client.get("/api/v1/ml/insights")
    assert r.status_code == 200
    body = r.json()
    assert body["count"] >= 1
    # data_maturity insight expected with only 60h
    assert any(i["type"] == "data_maturity" for i in body["insights"])
    # no tariff configured -> cost fields must be None, never invented
    for i in body["insights"]:
        if i["type"] == "nighttime_usage":
            assert i["estimated_cost"] is None


def test_forecast_horizon_validation(client):
    r = client.get("/api/v1/ml/forecast", params={"horizon": 0})
    assert r.status_code == 422
    r = client.get("/api/v1/ml/forecast", params={"horizon": 999})
    assert r.status_code == 422
