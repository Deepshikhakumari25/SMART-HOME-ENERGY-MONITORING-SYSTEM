"""Tests for forecasting: leakage, splits, metrics, insufficient data."""

import numpy as np
import pandas as pd
import pytest

from app.ml import forecasting as fc


def _series(n_hours: int, pattern: str = "daily") -> pd.DataFrame:
    """Synthetic hourly series - clearly labelled test fixture, NOT real
    telemetry."""
    idx = pd.date_range("2026-01-01", periods=n_hours, freq="1h", tz="UTC")
    t = np.arange(n_hours)
    if pattern == "daily":
        # daily cycle 0.2-1.0 kWh + tiny noise
        y = 0.6 + 0.4 * np.sin(2 * np.pi * (idx.hour / 24.0)) + \
            0.02 * np.sin(t / 7.0)
    else:
        y = np.full(n_hours, 0.5)
    return pd.DataFrame({"energy_kwh": y}, index=idx)


def test_insufficient_data():
    hourly = _series(10)
    res = fc.forecast(hourly, model_dir=":memory:", retrain=False)
    assert res.status == "insufficient_data"
    assert res.model_used is None
    assert res.points == []
    assert res.available_hours == 10


def test_baseline_seasonal_naive():
    hourly = _series(72)
    res = fc.forecast(hourly, horizon=24, model_dir=":memory:",
                      retrain=False)
    assert res.status == "ok"
    assert res.model_used == "seasonal_naive"
    assert len(res.points) == 24
    # prediction for hour t should equal value 24h earlier
    last = hourly.index[-1]
    p0 = res.points[0]
    expected_ts = last + pd.Timedelta(hours=1)
    past = expected_ts - pd.Timedelta(hours=24)
    j = int(np.abs(np.asarray(
        (hourly.index - past).total_seconds())).argmin())
    assert p0["energy_kwh"] == pytest.approx(
        float(hourly["energy_kwh"].iloc[j]), abs=1e-3)


def test_ml_model_trains_and_forecasts(tmp_path):
    hourly = _series(400)  # > 336 -> ML path
    res = fc.forecast(hourly, horizon=24, model_dir=str(tmp_path),
                      device_id="test-dev", retrain=True)
    assert res.status == "ok"
    assert res.model_used == "hgb"
    assert len(res.points) == 24
    assert res.metrics is not None
    for k in ("mae", "rmse", "r2", "n"):
        assert k in res.metrics
    assert res.metrics["n"] > 0
    # artifact + metrics written
    assert (tmp_path / "energy_forecast_test-dev.joblib").exists()
    assert (tmp_path / "energy_forecast_test-dev_metrics.json").exists()
    # predictions are sane (positive, same magnitude as history)
    vals = [p["energy_kwh"] for p in res.points]
    assert all(v > 0 for v in vals)
    assert max(vals) < 5.0


def test_chronological_split_no_shuffle():
    n = 100
    tr, va, te = fc.chronological_split(n)
    # slices must be contiguous and ordered in time
    assert tr.start == 0 and tr.stop <= va.start <= va.stop <= te.start
    assert te.stop == n
    # ratio sanity
    assert abs((tr.stop - tr.start) - 70) <= 1


def test_no_future_leakage_in_features():
    """Every lag/rolling feature at row t must equal a value from < t."""
    hourly = _series(50)
    X = fc.build_features(hourly)
    y = hourly["energy_kwh"]
    # lag features at row i must equal values from < i (i-24 >= 0 required)
    for i in [10, 25, 49]:
        assert X["lag_1h"].iloc[i] == pytest.approx(y.iloc[i - 1])
    for i in [24, 30, 49]:
        assert X["lag_24h"].iloc[i] == pytest.approx(y.iloc[i - 24])
    # first rows have NaN lags (no fabricated history)
    assert np.isnan(X["lag_24h"].iloc[0])
    assert np.isnan(X["lag_24h"].iloc[23])
    assert not np.isnan(X["lag_24h"].iloc[24])


def test_metrics_perfect_and_zero():
    y = np.array([1.0, 2.0, 3.0, 4.0])
    m = fc.regression_metrics(y, y)
    assert m["mae"] == pytest.approx(0.0)
    assert m["rmse"] == pytest.approx(0.0)
    assert m["r2"] == pytest.approx(1.0)
    m0 = fc.regression_metrics(y, np.zeros(4))
    assert m0["mae"] > 0


def test_forecast_points_future_timestamps():
    hourly = _series(60)
    res = fc.forecast(hourly, horizon=6, model_dir=":memory:", retrain=False)
    last = hourly.index[-1]
    for i, p in enumerate(res.points):
        ts = pd.Timestamp(p["timestamp"])
        assert ts == last + pd.Timedelta(hours=i + 1)
        assert ts > last  # strictly future - never backfills history
