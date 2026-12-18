"""Tests for the ML data pipeline (Phase 3A)."""

import numpy as np
import pandas as pd
import pytest

from app.ml import data_pipeline as dp


def _df(rows):
    return pd.DataFrame(rows)


def test_empty_pipeline():
    df = pd.DataFrame(columns=dp.RAW_COLUMNS)
    clean, rep = dp.clean_readings(df)
    hourly = dp.resample_hourly(clean)
    assert hourly.empty
    assert rep.n_raw == 0


def test_dedup_and_invalid():
    base = "2026-01-01T00:00:00+00:00"
    rows = [
        {"received_at": base, "real_power_w": 1000.0, "voltage": 230.0},
        {"received_at": base, "real_power_w": 2000.0, "voltage": 230.0},
        {"received_at": "2026-01-01T00:10:00+00:00",
         "real_power_w": 1000.0, "voltage": -5.0},   # invalid voltage
        {"received_at": "not-a-date", "real_power_w": 100.0},
    ]
    df = _df(rows)
    clean, rep = dp.clean_readings(df)
    assert rep.n_dropped_duplicate_ts == 1      # same ts kept last (2000W)
    assert rep.n_dropped_unparseable_ts == 1
    assert rep.n_dropped_invalid == 1           # negative voltage
    # duplicate kept the LAST value
    assert clean.loc[pd.Timestamp(base, tz="UTC"), "real_power_w"] == 2000.0
    # invalid voltage nulled, not row-dropped
    assert np.isnan(clean.loc[
        pd.Timestamp("2026-01-01T00:10:00+00:00", tz="UTC"), "voltage"])


def test_resample_hourly_energy_math():
    idx = pd.date_range("2026-01-01", periods=4, freq="15min", tz="UTC")
    df = pd.DataFrame({"real_power_w": [1000.0] * 4}, index=idx)
    hourly = dp.resample_hourly(df)
    assert len(hourly) == 1
    # mean 1000W over the hour -> 1.0 kWh
    assert hourly.iloc[0]["energy_kwh"] == pytest.approx(1.0)
    assert hourly.iloc[0]["n_samples"] == 4


def test_missing_hours_are_not_zero():
    # two hours of data separated by a 3-hour gap
    idx = list(pd.date_range("2026-01-01 00:00", periods=2, freq="30min",
                             tz="UTC")) + \
        list(pd.date_range("2026-01-01 05:00", periods=2, freq="30min",
                           tz="UTC"))
    df = pd.DataFrame({"real_power_w": [500.0] * 4},
                      index=pd.DatetimeIndex(idx))
    hourly = dp.resample_hourly(df)
    assert len(hourly) == 2
    hours = set(hourly.index.hour)
    assert hours == {0, 5}
    # no fabricated rows for hours 1-4
    assert 1 not in hours and 4 not in hours
    assert (hourly["energy_kwh"] > 0).all()


def test_null_power_excluded_from_mean():
    idx = pd.date_range("2026-01-01", periods=4, freq="15min", tz="UTC")
    df = pd.DataFrame({"real_power_w": [1000.0, np.nan, 1000.0, 1000.0]},
                      index=idx)
    hourly = dp.resample_hourly(df)
    # mean over 3 valid samples = 1000W -> 1.0 kWh; NaN is not zero
    assert hourly.iloc[0]["energy_kwh"] == pytest.approx(1.0)
    assert hourly.iloc[0]["n_samples"] == 3
