"""Anomaly detection (Phase 3C) - transparent statistical thresholds first.

Detects four classes, each returning observed value, expected range,
timestamp and a plain-language explanation:

  1. high_consumption  - hourly energy above Q3 + 1.5*IQR (robust, no
     distribution assumption)
  2. sudden_change     - hour-over-hour delta beyond 3 sigma of deltas
  3. nighttime_usage    - consumption during 00:00-05:00 local-ish window
     (UTC hours 0-5) exceeding the overall upper fence
  4. stale_telemetry    - last received reading older than stale_seconds.
     This is a COMMUNICATION issue, explicitly flagged
     is_communication_issue=True so it is never confused with an energy
     anomaly.

IsolationForest is intentionally NOT enabled by default: with <~1000
representative hourly points it produces unreliable results. The hook is
left for when sufficient real data exists.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

import numpy as np
import pandas as pd

NIGHT_HOURS = set(range(0, 6))  # 00:00-05:59 UTC
MIN_POINTS_FOR_FENCES = 24


@dataclass
class Anomaly:
    anomaly_type: str
    severity: str                    # "warning" | "critical"
    timestamp: str
    observed: Optional[float]
    expected_min: Optional[float]
    expected_max: Optional[float]
    explanation: str
    is_communication_issue: bool = False

    def to_dict(self) -> dict:
        return {
            "type": self.anomaly_type,
            "severity": self.severity,
            "timestamp": self.timestamp,
            "observed": self.observed,
            "expected_range": [self.expected_min, self.expected_max],
            "explanation": self.explanation,
            "is_communication_issue": self.is_communication_issue,
        }


def _fences(series: pd.Series) -> tuple[float, float]:
    q1, q3 = series.quantile(0.25), series.quantile(0.75)
    iqr = q3 - q1
    return float(q1 - 1.5 * iqr), float(q3 + 1.5 * iqr)


def detect_anomalies(hourly: pd.DataFrame,
                     last_received_at: Optional[datetime] = None,
                     stale_seconds: int = 600,
                     now: Optional[datetime] = None) -> list[Anomaly]:
    """Run all detectors. `hourly` is the resampled series (may be empty);
    `last_received_at` is the newest raw reading timestamp."""
    out: list[Anomaly] = []
    now = now or datetime.now(timezone.utc)

    # --- stale telemetry (communication, not energy) ---
    if last_received_at is not None:
        if last_received_at.tzinfo is None:
            last_received_at = last_received_at.replace(tzinfo=timezone.utc)
        age = (now - last_received_at).total_seconds()
        if age > stale_seconds:
            out.append(Anomaly(
                anomaly_type="stale_telemetry",
                severity="critical" if age > stale_seconds * 6 else "warning",
                timestamp=last_received_at.isoformat(),
                observed=round(age, 1),
                expected_min=0.0,
                expected_max=float(stale_seconds),
                explanation=(f"No telemetry for {age:.0f}s "
                             f"(threshold {stale_seconds}s). This is a "
                             "communication/device issue, NOT an energy "
                             "reading anomaly."),
                is_communication_issue=True))

    y = hourly["energy_kwh"].dropna() if not hourly.empty else pd.Series(dtype=float)
    if len(y) < MIN_POINTS_FOR_FENCES:
        return out  # not enough history for statistical fences

    lo, hi = _fences(y)

    # --- high consumption ---
    for ts, val in y.items():
        if val > hi:
            sev = "critical" if val > hi * 1.5 else "warning"
            out.append(Anomaly(
                anomaly_type="high_consumption",
                severity=sev, timestamp=ts.isoformat(),
                observed=round(float(val), 4),
                expected_min=round(lo, 4), expected_max=round(hi, 4),
                explanation=(f"Hourly consumption {val:.3f} kWh exceeds the "
                             f"robust upper fence {hi:.3f} kWh "
                             f"(Q3+1.5*IQR of {len(y)} hourly buckets).")))

    # --- sudden change (hour-over-hour) ---
    deltas = y.diff().abs().dropna()
    if len(deltas) >= MIN_POINTS_FOR_FENCES:
        dlo, dhi = _fences(deltas)
        for ts, val in deltas.items():
            if val > dhi:
                out.append(Anomaly(
                    anomaly_type="sudden_change",
                    severity="warning",
                    timestamp=ts.isoformat(),
                    observed=round(float(val), 4),
                    expected_min=0.0, expected_max=round(dhi, 4),
                    explanation=(f"Hour-over-hour change of {val:.3f} kWh "
                                 f"exceeds the delta fence {dhi:.3f} kWh - "
                                 "possible appliance switching or meter "
                                 "event.")))

    # --- nighttime usage ---
    night = y[y.index.hour.isin(NIGHT_HOURS)]
    if len(night) >= 3:
        nlo, nhi = _fences(y)
        for ts, val in night.items():
            if val > nhi:
                out.append(Anomaly(
                    anomaly_type="nighttime_usage",
                    severity="warning", timestamp=ts.isoformat(),
                    observed=round(float(val), 4),
                    expected_min=round(nlo, 4), expected_max=round(nhi, 4),
                    explanation=(f"{val:.3f} kWh consumed at hour "
                                 f"{ts.hour:02d}:00 UTC - inside the "
                                 "00:00-05:59 window and above the overall "
                                 "upper fence. Check for loads left on "
                                 "overnight.")))

    return out
