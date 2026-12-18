"""Timestamp-consistency tests for the isolated synthetic demo dataset.

Covers: historical ordering/anchoring/duplicates/UTC, forecast adjacency
and consecutiveness, anomaly containment, determinism, and synthetic/live
isolation. The demo series is generated in-memory only - these tests
never touch the live SQLite telemetry tables or MQTT.
"""

from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.ml import anomalies as ml_anomalies
from app.ml import demo_data, forecasting

PINNED_END = pd.Timestamp("2026-12-18 16:00", tz="UTC")


def _demo(end=PINNED_END, **kw):
    return demo_data.generate_demo_hourly(end=end, **kw)


# ---------------------------------------------------------------------------
# Historical timestamps
# ---------------------------------------------------------------------------

def test_historical_exactly_400_buckets():
    df = _demo()
    assert len(df) == demo_data.DEMO_HOURS == 400


def test_historical_chronological_order():
    df = _demo()
    assert df.index.is_monotonic_increasing
    diffs = df.index.to_series().diff().dropna()
    assert (diffs == pd.Timedelta(hours=1)).all()


def test_historical_no_duplicates():
    df = _demo()
    assert not df.index.has_duplicates
    assert df.index.is_unique


def test_historical_anchored_to_current_utc_hour():
    df = demo_data.generate_demo_hourly()  # live anchor
    now_floor = pd.Timestamp.now(tz="UTC").floor("h")
    # last bucket is the current simulated UTC hour (or one hour stale if
    # the wall clock crossed an hour boundary mid-call - still never future)
    assert df.index[-1] <= now_floor
    assert df.index[-1] >= now_floor - pd.Timedelta(hours=1)
    assert df.index[0] == df.index[-1] - pd.Timedelta(hours=399)


def test_historical_no_future_timestamps():
    df = _demo()
    assert (df.index <= PINNED_END).all()
    assert df.index[-1] == PINNED_END


def test_historical_utc_timezone_consistent():
    df = _demo()
    assert str(df.index.tz) == "UTC"
    assert df.index[0].utcoffset() == timedelta(0)
    assert df.index[-1].utcoffset() == timedelta(0)
    # naive end input is interpreted as UTC, not local time
    df_naive = demo_data.generate_demo_hourly(
        end=datetime(2026, 12, 18, 16, 0))
    assert df_naive.index[-1] == PINNED_END
    # non-UTC input is converted, not relabelled
    df_est = demo_data.generate_demo_hourly(
        end=pd.Timestamp("2026-12-18 11:00", tz="US/Eastern"))
    assert df_est.index[-1] == PINNED_END  # 11:00 EST == 16:00 UTC


def test_historical_date_range():
    df = _demo()
    assert df.index[0] == PINNED_END - pd.Timedelta(hours=399)
    assert df.index[-1] == PINNED_END


# ---------------------------------------------------------------------------
# Forecast timestamps
# ---------------------------------------------------------------------------

def test_forecast_starts_one_hour_after_history(tmp_path):
    hourly = _demo()
    res = forecasting.forecast(
        hourly, horizon=24, model_dir=str(tmp_path),
        device_id=demo_data.DEMO_DEVICE, retrain=True, persist=False,
        data_source=demo_data.DATA_SOURCE)
    assert res.status == "ok"
    pts = [pd.Timestamp(p["timestamp"]) for p in res.points]
    assert pts[0] == hourly.index[-1] + pd.Timedelta(hours=1)


def test_forecast_24_consecutive_future_hours(tmp_path):
    hourly = _demo()
    res = forecasting.forecast(
        hourly, horizon=24, model_dir=str(tmp_path),
        device_id=demo_data.DEMO_DEVICE, retrain=True, persist=False,
        data_source=demo_data.DATA_SOURCE)
    assert len(res.points) == 24
    pts = [pd.Timestamp(p["timestamp"]) for p in res.points]
    for i, ts in enumerate(pts):
        assert ts == hourly.index[-1] + pd.Timedelta(hours=i + 1)
        assert ts > hourly.index[-1]
    diffs = pd.Series(pts).diff().dropna().unique()
    assert list(diffs) == [pd.Timedelta(hours=1)]
    # every forecast timestamp is strictly after the whole history
    assert min(pts) > hourly.index[-1]
    assert max(pts) > hourly.index[-1]


def test_forecast_timestamps_utc(tmp_path):
    hourly = _demo()
    res = forecasting.forecast(
        hourly, horizon=24, model_dir=str(tmp_path),
        device_id=demo_data.DEMO_DEVICE, retrain=True, persist=False,
        data_source=demo_data.DATA_SOURCE)
    for p in res.points:
        ts = pd.Timestamp(p["timestamp"])
        assert ts.tzinfo is not None
        assert ts.utcoffset() == timedelta(0)


# ---------------------------------------------------------------------------
# Anomaly timestamps
# ---------------------------------------------------------------------------

def _anomalies(hourly):
    last_ts = hourly.index[-1].to_pydatetime()
    return ml_anomalies.detect_anomalies(
        hourly, last_received_at=last_ts, now=last_ts)


def test_anomalies_inside_historical_range():
    hourly = _demo()
    found = _anomalies(hourly)
    assert len(found) > 0
    for a in found:
        ts = pd.Timestamp(a.timestamp)
        assert hourly.index[0] <= ts <= hourly.index[-1], (
            f"{a.anomaly_type} at {a.timestamp} outside history")


def test_injected_anomalies_present_and_dated():
    """The three injected spikes must still exist at their fixed clock
    hours relative to the anchored end - never in the future."""
    hourly = _demo()
    y = hourly["energy_kwh"]
    end = PINNED_END

    def at(days_ago: int, hour: int):
        target = (end - pd.Timedelta(days=days_ago)).normalize() \
            + pd.Timedelta(hours=hour)
        return y.loc[target]

    assert at(1, 19) == pytest.approx(2.8)    # evening spike
    assert at(2, 3) == pytest.approx(1.9)     # 03:00 spike
    step = at(3, 18)
    assert step >= 1.6                        # sudden_change step start
    # step persists for 6 h
    for h in range(18, 24):
        assert at(3, h) >= 1.6

    # detected anomalies cover the injected classes
    types = {a.anomaly_type for a in _anomalies(hourly)}
    assert {"high_consumption", "nighttime_usage"} <= types


def test_anomaly_timestamps_utc():
    hourly = _demo()
    for a in _anomalies(hourly):
        ts = pd.Timestamp(a.timestamp)
        assert ts.tzinfo is not None
        assert ts.utcoffset() == timedelta(0)


# ---------------------------------------------------------------------------
# Determinism + isolation
# ---------------------------------------------------------------------------

def test_deterministic_generation():
    a = _demo()
    b = _demo()
    pd.testing.assert_index_equal(a.index, b.index)
    pd.testing.assert_series_equal(a["energy_kwh"], b["energy_kwh"])


def test_different_seed_changes_values_not_shape():
    a = _demo(seed=42)
    b = _demo(seed=7)
    assert len(a) == len(b)
    pd.testing.assert_index_equal(a.index, b.index)
    assert not a["energy_kwh"].equals(b["energy_kwh"])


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


def test_demo_forecast_api_timestamps(client):
    """End-to-end: demo forecast points start exactly one hour after the
    last historical bucket and are all in the future, labelled synthetic."""
    r = client.get("/api/v1/ml/demo/forecast", params={"horizon": 24})
    assert r.status_code == 200
    body = r.json()
    assert body["data_source"] == "synthetic_demo"
    assert body["status"] == "ok"
    assert len(body["points"]) == 24

    hist = demo_data.generate_demo_hourly()
    pts = [pd.Timestamp(p["timestamp"]) for p in body["points"]]
    # allow one hour of wall-clock drift between the two generator calls
    last_hist = hist.index[-1]
    assert pts[0] in (
        last_hist + pd.Timedelta(hours=1),
        last_hist + pd.Timedelta(hours=2),
    )
    assert all(p > last_hist for p in pts)
    diffs = pd.Series(pts).diff().dropna().unique()
    assert list(diffs) == [pd.Timedelta(hours=1)]


def test_demo_anomalies_api_inside_history(client):
    r = client.get("/api/v1/ml/demo/anomalies", params={"hours": 400})
    assert r.status_code == 200
    body = r.json()
    assert body["data_source"] == "synthetic_demo"
    hist = demo_data.generate_demo_hourly()
    for a in body["anomalies"]:
        ts = pd.Timestamp(a["timestamp"])
        assert hist.index[0] - pd.Timedelta(hours=1) <= ts \
            <= hist.index[-1] + pd.Timedelta(hours=1)
        assert a["data_source"] == "synthetic_demo"


def test_demo_isolation_no_db_no_mqtt(client, tmp_path):
    """Synthetic endpoints must not write readings, model artifacts, or
    publish anywhere - verified by row counts and empty model dir."""
    from app.database import get_db
    db = get_db(client.app.state.settings.database_url)
    before = len(db.fetch_readings())

    client.get("/api/v1/ml/demo/readiness")
    client.get("/api/v1/ml/demo/forecast")
    client.get("/api/v1/ml/demo/anomalies", params={"hours": 400})
    client.get("/api/v1/ml/demo/insights")
    client.get("/api/v1/ml/demo/model")

    assert len(db.fetch_readings()) == before
    model_dir = tmp_path / "models"
    if model_dir.exists():
        assert list(model_dir.iterdir()) == []
