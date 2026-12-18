"""Isolated synthetic demo dataset for the AI Intelligence dashboard.

PURPOSE: let reviewers see the full ML pipeline (forecast, anomalies,
insights, model metrics) before ~14 days of real telemetry exist.

HARD RULES (enforced by design + tests):
- NEVER touches the SQLite database or InfluxDB.
- Series is generated in-memory per request; nothing is persisted as
  telemetry.
- Demo model artifacts are never written to the production model dir.
- Every demo API response carries data_source="synthetic_demo".
"""

from __future__ import annotations

import numpy as np
import pandas as pd

DEMO_HOURS = 400          # ~16.7 days -> above the 336 h model threshold
DEMO_DEVICE = "demo-synthetic"
DATA_SOURCE = "synthetic_demo"


def generate_demo_hourly(hours: int = DEMO_HOURS,
                         seed: int = 42,
                         end: "pd.Timestamp | None" = None) -> pd.DataFrame:
    """Deterministic synthetic household series.

    Pattern: baseline ~0.35 kWh/h, morning peak ~07-09, evening peak
    ~18-22, low overnight ~0.15-0.25, weekend slightly higher midday.
    Three controlled anomalies are injected at fixed clock hours:
      evening 19:00 (2 days ago) -> high_consumption spike (2.8 kWh)
      night   03:00 (3 days ago) -> nighttime_usage spike (1.9 kWh)
      evening 18:00 (4 days ago) -> sudden_change step up to 1.6 kWh x6h

    Timestamps: exactly `hours` hourly buckets in UTC, ending at `end`
    (default: current UTC hour, floored). `end` is injectable so tests
    can pin the anchor and verify ordering/determinism exactly.
    """
    hours = int(hours)
    if hours < 1:
        raise ValueError("hours must be >= 1")
    rng = np.random.default_rng(seed)
    end = pd.Timestamp(end) if end is not None else \
        pd.Timestamp.now(tz="UTC")
    if end.tzinfo is None:
        end = end.tz_localize("UTC")
    else:
        end = end.tz_convert("UTC")
    end = end.floor("h")
    start = end - pd.Timedelta(hours=hours - 1)
    idx = pd.date_range(start=start, end=end, freq="1h")
    if len(idx) != hours:  # defensive: never emit a partial/extra bucket
        idx = pd.date_range(end=end, periods=hours, freq="1h")

    hour = idx.hour.values
    dow = idx.dayofweek.values
    t = np.arange(hours, dtype=float)

    # daily shape: night low, morning + evening peaks
    daily = (
        0.18
        + 0.55 * np.exp(-0.5 * ((hour - 8.0) / 1.6) ** 2)   # morning
        + 0.75 * np.exp(-0.5 * ((hour - 20.0) / 2.2) ** 2)  # evening
        + 0.10 * np.exp(-0.5 * ((hour - 13.0) / 3.0) ** 2)  # midday
    )
    weekend = np.where(np.isin(dow, [5, 6]), 0.25, 0.0)     # Sat/Sun bump
    weekly = 0.05 * np.sin(2 * np.pi * t / (24 * 7))        # slow weekly wave
    noise = rng.normal(0, 0.015, hours)

    y = daily + weekend + weekly + noise
    y = np.clip(y, 0.05, None)

    # controlled anomalies at deterministic clock hours (last 3 days)
    def idx_of_hour(target_hour: int, days_ago: int = 1) -> int:
        """Index of the bucket `days_ago` days back at target_hour."""
        target = (end - pd.Timedelta(days=days_ago)).normalize() \
            + pd.Timedelta(hours=target_hour)
        diffs = np.abs(np.asarray((idx - target).total_seconds()))
        return int(diffs.argmin())

    y[idx_of_hour(19, days_ago=1)] = 2.8    # high_consumption (evening)
    y[idx_of_hour(3, days_ago=2)] = 1.9     # nighttime_usage (03:00)
    step = idx_of_hour(18, days_ago=3)      # sudden_change: step up 6 h
    y[step:step + 6] = np.maximum(y[step:step + 6], 1.6)

    df = pd.DataFrame({"energy_kwh": y}, index=idx)
    df.attrs["data_source"] = DATA_SOURCE
    df.attrs["device_id"] = DEMO_DEVICE
    return df


def demo_readiness() -> dict:
    df = generate_demo_hourly()
    span_h = (df.index[-1] - df.index[0]).total_seconds() / 3600
    return {
        "data_source": DATA_SOURCE,
        "device_id": DEMO_DEVICE,
        "hourly_buckets": int(len(df)),
        "hours_missing": 0,
        "coverage_ratio": 1.0,
        "data_span_hours": round(float(span_h + 1), 2),
        "sufficient_for_baseline": True,
        "sufficient_for_model": 336,
        "ready_for_ml_model": len(df) >= 336,
        "notes": [
            "SYNTHETIC DEMONSTRATION DATA — deterministic generator, "
            "not recorded telemetry.",
            "Contains 3 injected anomalies for detector demonstration.",
            "Metrics describe this synthetic series only — NOT "
            "real-world accuracy.",
        ],
    }
