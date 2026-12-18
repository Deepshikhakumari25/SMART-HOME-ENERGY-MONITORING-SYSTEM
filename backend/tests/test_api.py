"""API endpoint tests using FastAPI TestClient (no broker required)."""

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
    )
    app = create_app(settings)
    with TestClient(app) as c:
        yield c


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_devices_empty(client):
    resp = client.get("/api/v1/devices")
    assert resp.status_code == 200
    assert resp.json() == []


def test_latest_empty(client):
    resp = client.get("/api/v1/energy/latest")
    assert resp.status_code == 200
    body = resp.json()
    assert body["reading"] is None


def test_summary_404_when_no_data(client):
    resp = client.get("/api/v1/energy/summary", params={"device_id": "nope"})
    assert resp.status_code == 404


def test_summary_requires_device_id(client):
    resp = client.get("/api/v1/energy/summary")
    assert resp.status_code == 422


def test_summary_with_inserted_data(client):
    from app.database import get_db
    db = get_db(client.app.state.settings.database_url)
    db.insert_reading({
        "device_id": "energy-node-001",
        "schema_version": "1.0",
        "voltage": 230.0,
        "current": 4.0,
        "real_power": 900.0,
        "apparent_power": 950.0,
        "power_factor": 0.95,
        "frequency": 50.0,
        "energy_kwh": 10.0,
        "measurement_status": "ok",
    })
    resp = client.get("/api/v1/energy/summary",
                      params={"device_id": "energy-node-001"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["sample_count"] == 1
    assert body["avg_real_power_w"] == pytest.approx(900.0)


def test_timeseries_empty(client):
    resp = client.get("/api/v1/energy/timeseries")
    assert resp.status_code == 200
    body = resp.json()
    assert body["count"] == 0
    assert body["points"] == []


def test_timeseries_returns_points(client):
    from app.database import get_db
    db = get_db(client.app.state.settings.database_url)
    db.insert_reading({
        "device_id": "energy-node-001", "schema_version": "1.0",
        "voltage": 230.0, "current": 4.0, "real_power": 900.0,
        "energy_kwh": 12.0,
    })
    resp = client.get("/api/v1/energy/timeseries",
                      params={"device_id": "energy-node-001"})
    assert resp.status_code == 200
    pts = resp.json()["points"]
    assert len(pts) == 1
    assert pts[0]["real_power_w"] == 900.0
    assert pts[0]["energy_kwh"] == 12.0
