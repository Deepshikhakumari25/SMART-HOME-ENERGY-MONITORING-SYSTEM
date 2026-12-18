"""Tests for anomaly detection (Phase 3C)."""

from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import pytest

from app.ml import anomalies as an


def _hourly(n=72, base=0.5, seed=0):
    idx = pd.date_range("2026-01-10", periods=n, freq="1h", tz="UTC")
    # constant baseline - injected spikes in tests are the only anomalies
    y = np.full(n, base)
    return pd.DataFrame({"energy_kwh": y}, index=idx)


def _dicts(found):
    return [a.to_dict() for a in found]


def test_clean_series_no_anomalies():
    hourly = _hourly()
    now = hourly.index[-1] + timedelta(minutes=5)
    found = _dicts(an.detect_anomalies(hourly, last_received_at=now, now=now))
    energy = [a for a in found if not a["is_communication_issue"]]
    assert energy == []


def test_high_consumption_detected():
    hourly = _hourly()
    hourly.loc[hourly.index[30], "energy_kwh"] = 5.0   # ~10x normal
    now = hourly.index[-1] + timedelta(minutes=5)
    found = _dicts(an.detect_anomalies(hourly, last_received_at=now, now=now))
    hc = [a for a in found if a["type"] == "high_consumption"]
    assert len(hc) == 1
    a = hc[0]
    assert a["observed"] == pytest.approx(5.0)
    assert a["expected_range"][1] is not None and a["expected_range"][1] < 5.0
    assert "kWh" in a["explanation"]


def test_sudden_change_detected():
    hourly = _hourly()
    hourly.loc[hourly.index[40], "energy_kwh"] = 4.0
    now = hourly.index[-1] + timedelta(minutes=5)
    found = _dicts(an.detect_anomalies(hourly, last_received_at=now, now=now))
    sc = [a for a in found if a["type"] == "sudden_change"]
    assert len(sc) >= 1
    # the spike produces a large up- and down-delta
    assert max(a["observed"] for a in sc) > 3.0


def test_nighttime_usage_detected():
    hourly = _hourly()
    # put a large value in hour 2 UTC
    ts = hourly.index[2]
    assert ts.hour == 2
    hourly.loc[ts, "energy_kwh"] = 4.0
    now = hourly.index[-1] + timedelta(minutes=5)
    found = _dicts(an.detect_anomalies(hourly, last_received_at=now, now=now))
    nu = [a for a in found if a["type"] == "nighttime_usage"]
    assert len(nu) >= 1


def test_stale_telemetry_is_communication_issue():
    hourly = _hourly()
    stale_ts = hourly.index[-1] - timedelta(hours=3)
    now = hourly.index[-1]
    found = _dicts(an.detect_anomalies(hourly, last_received_at=stale_ts,
                                       stale_seconds=600, now=now))
    st = [a for a in found if a["type"] == "stale_telemetry"]
    assert len(st) == 1
    assert st[0]["is_communication_issue"] is True
    assert "communication" in st[0]["explanation"].lower()


def test_insufficient_history_no_energy_anomalies():
    hourly = _hourly(n=10)
    now = hourly.index[-1]
    found = _dicts(an.detect_anomalies(hourly, last_received_at=now, now=now))
    energy = [a for a in found if not a["is_communication_issue"]]
    assert energy == []


def test_anomaly_dict_shape():
    hourly = _hourly()
    hourly.loc[hourly.index[30], "energy_kwh"] = 5.0
    now = hourly.index[-1]
    for a in an.detect_anomalies(hourly, last_received_at=now, now=now):
        d = a.to_dict()
        for k in ("type", "severity", "timestamp", "observed",
                  "expected_range", "explanation",
                  "is_communication_issue"):
            assert k in d
