"""Rule-based energy recommendations (Phase 3D).

Every recommendation cites the data it came from. Money estimates are
produced ONLY when a tariff (price_per_kwh) is explicitly configured -
the system never invents tariffs or guaranteed savings.
"""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd


def _kwh(value: float) -> str:
    return f"{value:.3f} kWh"


def generate_insights(hourly: pd.DataFrame,
                      anomalies: list[dict],
                      price_per_kwh: Optional[float] = None
                      ) -> list[dict]:
    """Return a list of insight dicts. Empty/insufficient data -> []."""
    insights: list[dict] = []
    if hourly.empty or "energy_kwh" not in hourly.columns:
        return insights

    y = hourly["energy_kwh"].dropna()
    if len(y) < 24:
        return insights

    total = float(y.sum())
    mean = float(y.mean())

    # --- 1. Peak consumption period ---
    peak_hour = int(y.groupby(y.index.hour).mean().idxmax())
    peak_val = float(y.groupby(y.index.hour).mean().max())
    if peak_val > mean * 1.25:
        insights.append({
            "type": "peak_period",
            "severity": "info",
            "title": "Daily peak around "
                     f"{peak_hour:02d}:00",
            "detail": (f"Mean consumption at {peak_hour:02d}:00 is "
                       f"{_kwh(peak_val)}/h vs overall mean "
                       f"{_kwh(mean)}/h. Consider shifting flexible loads "
                       "(EV charging, laundry, water heating) outside this "
                       "window if your tariff rewards it."),
            "data_basis": f"{len(y)} hourly buckets",
        })

    # --- 2. Nighttime usage share ---
    night = y[y.index.hour.isin(range(0, 6))]
    night_share = float(night.sum() / total) if total > 0 else 0.0
    if night_share > 0.20 and len(night) >= 6:
        est_kwh = float(night.sum() - mean * len(night))
        est_cost = est_kwh * price_per_kwh if price_per_kwh else None
        insights.append({
            "type": "nighttime_usage",
            "severity": "warning" if night_share > 0.35 else "info",
            "title": f"{night_share:.0%} of consumption occurs 00:00-05:59",
            "detail": (f"Night hours account for {_kwh(float(night.sum()))} "
                       f"of {_kwh(total)} total. Review always-on devices, "
                       "standby loads, or schedules that run overnight."),
            "potential_saving_kwh_per_period": round(est_kwh, 3),
            "estimated_cost": (round(est_cost, 2)
                               if est_cost is not None else None),
            "cost_note": (None if price_per_kwh
                          else "No tariff configured "
                               "(ENERGY_PRICE_PER_KWH) - energy delta only, "
                               "no money estimate."),
        })

    # --- 3. Consumption variability ---
    cv = float(y.std() / mean) if mean > 0 else 0.0
    if cv > 0.6:
        insights.append({
            "type": "high_variability",
            "severity": "info",
            "title": "Highly variable consumption",
            "detail": (f"Coefficient of variation {cv:.2f} - usage is "
                       "spiky rather than steady. Check for intermittent "
                       "high-draw devices; a few large loads dominate the "
                       "bill more than many small ones."),
            "data_basis": f"{len(y)} hourly buckets",
        })

    # --- 4. Anomaly-driven insight ---
    energy_anoms = [a for a in anomalies
                    if not a.get("is_communication_issue")]
    if energy_anoms:
        worst = max(energy_anoms,
                    key=lambda a: abs(a.get("observed") or 0))
        insights.append({
            "type": "anomaly_followup",
            "severity": worst.get("severity", "info"),
            "title": f"{len(energy_anoms)} energy anomaly/anomalies detected",
            "detail": (f"Most significant: {worst['type']} at "
                       f"{worst['timestamp']} (observed "
                       f"{worst.get('observed')}, expected range "
                       f"{worst.get('expected_range')}). Investigate what "
                       "was running at that time."),
            "data_basis": "anomaly detector output",
        })

    # --- 5. Data maturity ---
    if len(y) < 336:
        insights.append({
            "type": "data_maturity",
            "severity": "info",
            "title": "Limited history",
            "detail": (f"Only {len(y)} hourly buckets collected. "
                       "Recommendations and forecasts become reliable "
                       "after ~2 weeks (336 h) of continuous telemetry."),
            "data_basis": f"{len(y)} hourly buckets",
        })

    return insights
