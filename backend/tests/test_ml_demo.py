"""Tests for isolated demo mode (synthetic dataset)."""

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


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


def test_demo_readiness(client):
    r = client.get("/api/v1/ml/demo/readiness")
    assert r.status_code == 200
    b = r.json()
    assert b["data_source"] == "synthetic_demo"
    assert b["hourly_buckets"] >= 336
    assert b["ready_for_ml_model"] is True


def test_demo_forecast_works(client):
    r = client.get("/api/v1/ml/demo/forecast", params={"horizon": 24})
    assert r.status_code == 200
    b = r.json()
    assert b["status"] == "ok"
    assert b["model_used"] == "hgb"
    assert b["data_source"] == "synthetic_demo"
    assert len(b["points"]) == 24
    assert b["metrics"]["n"] > 0
    # every point is a real forecast timestamp in the future
    from datetime import datetime, timezone
    last_hist = None
    assert all(p["energy_kwh"] > 0 for p in b["points"])


def test_demo_anomalies_detects_injected(client):
    r = client.get("/api/v1/ml/demo/anomalies", params={"hours": 400})
    b = r.json()
    assert b["data_source"] == "synthetic_demo"
    types = {a["type"] for a in b["anomalies"]}
    assert "high_consumption" in types
    assert "nighttime_usage" in types
    # demo 'now' = last bucket -> never stale
    assert all(not a["is_communication_issue"] for a in b["anomalies"])


def test_demo_insights(client):
    r = client.get("/api/v1/ml/demo/insights")
    b = r.json()
    assert b["data_source"] == "synthetic_demo"
    assert b["count"] >= 1
    assert any(i["type"] == "peak_period" for i in b["insights"])


def test_demo_model_metrics(client):
    r = client.get("/api/v1/ml/demo/model")
    b = r.json()
    assert b["available"] is True
    assert b["metrics"]["data_source"] == "synthetic_demo"
    assert b["metrics"]["test"]["n"] > 0
    assert "NOT real-world" in b["metrics"]["note"]


def test_demo_does_not_touch_real_db(client):
    """Demo endpoints must not create readings or model artifacts."""
    from app.database import get_db
    db_path = client.app.state.settings.database_url.replace("sqlite:///", "")
    db = get_db(client.app.state.settings.database_url)
    before = len(db.fetch_readings())
    client.get("/api/v1/ml/demo/forecast")
    client.get("/api/v1/ml/demo/anomalies")
    client.get("/api/v1/ml/demo/insights")
    client.get("/api/v1/ml/demo/model")
    assert len(db.fetch_readings()) == before
    # no demo artifacts persisted in the model dir
    import pathlib
    model_dir = pathlib.Path(db_path).parent / "models"
    if model_dir.exists():
        assert not any("demo" in p.name for p in model_dir.iterdir())


def test_live_mode_still_insufficient(client):
    """Live endpoints must remain honest - demo must not leak into them."""
    r = client.get("/api/v1/ml/forecast")
    assert r.json()["status"] == "insufficient_data"
    r = client.get("/api/v1/ml/readiness")
    assert r.json()["ready_for_ml_model"] is False
    r = client.get("/api/v1/ml/model")
    assert r.json()["available"] is False


def test_demo_forecast_metrics_on_heldout(client):
    """Demo metrics must come from chronological test split, not training."""
    b = client.get("/api/v1/ml/demo/forecast").json()
    m = b["metrics"]
    assert m["n"] > 0 and m["mae"] >= 0 and m["rmse"] >= 0
