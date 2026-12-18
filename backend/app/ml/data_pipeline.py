"""ML data pipeline: raw readings -> cleaned -> hourly energy series.

Honesty rules enforced here:
- Missing readings are NEVER treated as zero consumption. Hours without
  data produce NaN, not 0.
- Duplicate timestamps keep the last received row.
- Invalid electrical values (negative voltage/current where present,
  non-finite numbers) are dropped and counted, not silently repaired.
- Cumulative energy_kwh is NOT used for interval consumption; hourly
  energy is derived from mean real_power (W) over each hour.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd

# Plausibility bounds (wide - firmware already validates; this is a second
# line of defence for stored/corrupt data)
BOUNDS = {
    "voltage": (0.0, 400.0),
    "current": (-500.0, 500.0),
    "real_power_w": (-100000.0, 1000000.0),
    "apparent_power_va": (0.0, 1000000.0),
    "power_factor": (-1.5, 1.5),
    "frequency_hz": (0.0, 100.0),
    "energy_kwh": (0.0, 10_000_000.0),
}

RAW_COLUMNS = [
    "received_at", "device_timestamp", "measurement_status",
    "voltage", "current", "real_power_w", "apparent_power_va",
    "power_factor", "frequency_hz", "energy_kwh",
]


@dataclass
class PipelineReport:
    n_raw: int = 0
    n_dropped_duplicate_ts: int = 0
    n_dropped_unparseable_ts: int = 0
    n_dropped_invalid: int = 0
    n_hours_with_data: int = 0
    n_hours_missing: int = 0
    first_ts: Optional[str] = None
    last_ts: Optional[str] = None
    coverage_ratio: float = 0.0
    notes: list[str] = field(default_factory=list)


def load_readings(db, device_id: Optional[str] = None,
                  limit: Optional[int] = None) -> pd.DataFrame:
    """Load stored readings into a DataFrame indexed by received_at."""
    rows = db.fetch_readings(device_id=device_id, limit=limit)
    if not rows:
        return pd.DataFrame(columns=RAW_COLUMNS)
    df = pd.DataFrame(rows)
    for col in RAW_COLUMNS:
        if col not in df.columns:
            df[col] = np.nan
    df = df[RAW_COLUMNS].copy()
    df["received_at"] = pd.to_datetime(df["received_at"], utc=True,
                                       errors="coerce")
    return df


def clean_readings(df: pd.DataFrame) -> tuple[pd.DataFrame, PipelineReport]:
    """Drop duplicates/unparseable timestamps/out-of-bounds values."""
    rep = PipelineReport(n_raw=len(df))
    if df.empty:
        return df, rep

    if "received_at" in df.columns:
        df["received_at"] = pd.to_datetime(df["received_at"], utc=True,
                                           errors="coerce")
    df = df.dropna(subset=["received_at"]).copy()
    rep.n_dropped_unparseable_ts = rep.n_raw - len(df)

    # de-duplicate timestamps, keep last received
    before = len(df)
    df = df.sort_values("received_at").drop_duplicates(
        subset="received_at", keep="last")
    rep.n_dropped_duplicate_ts = before - len(df)
    df = df.set_index("received_at").sort_index()

    # bounds check per measurement column
    for col, (lo, hi) in BOUNDS.items():
        if col in df.columns:
            vals = pd.to_numeric(df[col], errors="coerce")
            bad = vals.notna() & ((vals < lo) | (vals > hi))
            rep.n_dropped_invalid += int(bad.sum())
            df.loc[bad, col] = np.nan

    rep.first_ts = df.index.min().isoformat() if len(df) else None
    rep.last_ts = df.index.max().isoformat() if len(df) else None
    return df, rep


def resample_hourly(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate cleaned readings into hourly buckets.

    Produces one row per hour that HAS data:
      energy_kwh   - mean(real_power_w)/1000  (W averaged over the hour -> kWh)
      power_w_mean - mean real power (W)
      n_samples    - readings in the hour
      coverage     - n_samples / median samples-per-hour (NaN if unknown)

    Hours with no readings are simply absent - callers must NOT fill them
    with zeros.
    """
    if df.empty or "real_power_w" not in df.columns:
        return pd.DataFrame(
            columns=["energy_kwh", "power_w_mean", "n_samples", "coverage"])

    g = df["real_power_w"].resample("1h")
    hourly = pd.DataFrame({
        "power_w_mean": g.mean(),
        "n_samples": g.count(),
    })
    hourly["energy_kwh"] = hourly["power_w_mean"] / 1000.0
    med = hourly["n_samples"].median()
    hourly["coverage"] = (hourly["n_samples"] / med) if med and med > 0 \
        else np.nan
    return hourly.dropna(subset=["energy_kwh"])


def build_hourly_series(db, device_id: Optional[str] = None,
                        limit: Optional[int] = None
                        ) -> tuple[pd.DataFrame, PipelineReport]:
    """Full pipeline: load -> clean -> hourly resample + quality report."""
    raw = load_readings(db, device_id=device_id, limit=limit)
    clean, rep = clean_readings(raw)
    hourly = resample_hourly(clean)

    rep.n_hours_with_data = len(hourly)
    if len(hourly) >= 2:
        span_h = (hourly.index[-1] - hourly.index[0]).total_seconds() / 3600
        rep.n_hours_missing = int(round(span_h + 1)) - len(hourly)
        rep.coverage_ratio = len(hourly) / (span_h + 1) if span_h >= 0 else 0.0
    if rep.n_hours_missing > 0:
        rep.notes.append(
            f"{rep.n_hours_missing} hourly buckets have no data - treated as "
            "missing, NOT zero consumption")
    return hourly, rep
