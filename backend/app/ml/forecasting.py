"""Lightweight energy forecasting (Phase 3B).

Two model tiers, chosen by available history:
  - baseline: seasonal-naive (same hour, previous day) - needs >=48 hourly
    points; persistence fallback below that.
  - ML: scikit-learn HistGradientBoostingRegressor on cyclic time features
    + lag/rolling features - needs >=336 hourly points (14 days) to be
    considered reliable. The model natively handles NaN (missing hours),
    so gaps are never filled with fake zeros.

Chronological train/validation/test split (70/15/15) - never shuffled,
never leaking future data into features. All lag/rolling features use only
past values (shifted), verified by test_ml_forecast.py.

Model artifacts are stored via joblib under ml_model_dir and are NOT
committed to git (data/ is ignored). Metrics are persisted alongside.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, \
    r2_score

MIN_HOURS_MODEL = 336
MIN_HOURS_BASELINE = 48
SPLIT_RATIOS = (0.70, 0.15)  # train / validation; remainder = test

FEATURE_COLS = [
    "hour_sin", "hour_cos", "dow_sin", "dow_cos",
    "lag_1h", "lag_24h", "lag_168h",
    "roll_mean_24h", "roll_mean_168h",
]


@dataclass
class ForecastResult:
    status: str = "insufficient_data"  # "ok" | "insufficient_data"
    model_used: Optional[str] = None  # "hgb" | "seasonal_naive" | "persistence"
    horizon_hours: int = 24
    points: list[dict] = field(default_factory=list)
    metrics: Optional[dict] = None
    required_hours: int = MIN_HOURS_MODEL
    available_hours: int = 0
    data_source: str = "live"
    notes: list[str] = field(default_factory=list)


def _time_features(idx: pd.DatetimeIndex) -> pd.DataFrame:
    hour = idx.hour + idx.minute / 60.0
    dow = idx.dayofweek
    return pd.DataFrame({
        "hour_sin": np.sin(2 * np.pi * hour / 24),
        "hour_cos": np.cos(2 * np.pi * hour / 24),
        "dow_sin": np.sin(2 * np.pi * dow / 7),
        "dow_cos": np.cos(2 * np.pi * dow / 7),
    }, index=idx)


def build_features(hourly: pd.DataFrame) -> pd.DataFrame:
    """Feature matrix aligned to hourly.index. All lag/rolling features are
    shifted so row t only sees data from before t (no leakage)."""
    y = hourly["energy_kwh"]
    X = _time_features(hourly.index)
    X["lag_1h"] = y.shift(1)
    X["lag_24h"] = y.shift(24)
    X["lag_168h"] = y.shift(168)
    X["roll_mean_24h"] = y.shift(1).rolling(24, min_periods=6).mean()
    X["roll_mean_168h"] = y.shift(1).rolling(168, min_periods=24).mean()
    return X[FEATURE_COLS]


def chronological_split(n: int) -> tuple[slice, slice, slice]:
    """70/15/15 chronological split indices."""
    n_train = int(n * SPLIT_RATIOS[0])
    n_val = int(n * (SPLIT_RATIOS[0] + SPLIT_RATIOS[1]))
    return slice(0, n_train), slice(n_train, n_val), slice(n_val, n)


def regression_metrics(y_true, y_pred) -> dict:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    mask = np.isfinite(y_true) & np.isfinite(y_pred)
    if mask.sum() == 0:
        return {"mae": None, "rmse": None, "r2": None, "n": 0}
    yt, yp = y_true[mask], y_pred[mask]
    return {
        "mae": float(mean_absolute_error(yt, yp)),
        "rmse": float(mean_squared_error(yt, yp) ** 0.5),
        "r2": float(r2_score(yt, yp)) if len(yt) > 1 else None,
        "n": int(mask.sum()),
    }


def _seasonal_naive_predict(hourly: pd.DataFrame, horizon: int) -> list[float]:
    """Predict each future hour as the value 24h earlier; falls back to the
    most recent value when <24h of history exists."""
    y = hourly["energy_kwh"]
    last_ts = hourly.index[-1]
    preds = []
    for h in range(1, horizon + 1):
        target = last_ts + timedelta(hours=h)
        past = target - timedelta(hours=24)
        # nearest available bucket within +/-30min
        if len(y) >= 2:
            diffs = np.abs(np.asarray(
                (y.index - past).total_seconds()))
            j = int(diffs.argmin())
            if diffs[j] <= 1800:
                preds.append(float(y.iloc[j]))
                continue
        preds.append(float(y.iloc[-1]))
    return preds


def train_model(hourly: pd.DataFrame, model_dir: str | Path,
                device_id: str = "unknown",
                persist: bool = True) -> dict:
    """Train HGB on chronological split, evaluate on held-out test, save
    artifact + metrics. Returns metrics dict."""
    X = build_features(hourly)
    y = hourly["energy_kwh"]
    valid = X.notna().all(axis=1) & y.notna()
    Xv, yv = X[valid], y[valid]
    tr, va, te = chronological_split(len(Xv))

    model = HistGradientBoostingRegressor(
        max_iter=200, learning_rate=0.06, max_leaf_nodes=31,
        l2_regularization=1.0, random_state=42)
    model.fit(Xv.iloc[tr], yv.iloc[tr])

    val_pred = model.predict(Xv.iloc[va])
    test_pred = model.predict(Xv.iloc[te])
    metrics = {
        "model": "hist_gradient_boosting",
        "train_n": int(tr.stop - tr.start),
        "val_n": int(va.stop - va.start),
        "test_n": int(te.stop - te.start),
        "validation": regression_metrics(yv.iloc[va], val_pred),
        "test": regression_metrics(yv.iloc[te], test_pred),
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "device_id": device_id,
        "n_hours": len(yv),
    }

    if persist:
        out = Path(model_dir)
        out.mkdir(parents=True, exist_ok=True)
        artifact = out / f"energy_forecast_{device_id}.joblib"
        joblib.dump({"model": model, "feature_cols": FEATURE_COLS,
                     "trained_at": metrics["trained_at"]}, artifact)
        (out / f"energy_forecast_{device_id}_metrics.json").write_text(
            json.dumps(metrics, indent=2))
    metrics["_model"] = model  # in-memory handle; never serialized
    return metrics


def _recursive_predict(model, hourly: pd.DataFrame, horizon: int) -> list[float]:
    """Iterative multi-step forecast: each step appends its prediction to
    the series so lag features see predicted (not real) past values."""
    y = hourly["energy_kwh"].copy()
    idx = hourly.index
    preds = []
    for h in range(horizon):
        future_ts = idx[-1] + timedelta(hours=h + 1)
        # build a one-row feature frame using extended series
        ext_idx = idx.append(pd.DatetimeIndex([future_ts]))
        ext_y = pd.concat([y, pd.Series([np.nan], index=[future_ts])])
        ext_hourly = pd.DataFrame({"energy_kwh": ext_y.reindex(ext_idx)})
        X = build_features(ext_hourly).iloc[[-1]]
        p = float(model.predict(X)[0])
        preds.append(p)
        y.loc[future_ts] = p
    return preds


def forecast(hourly: pd.DataFrame, horizon: int = 24,
             model_dir: str | Path = "./data/models",
             device_id: str = "unknown",
             retrain: bool = True,
             persist: bool = True,
             data_source: str = "live") -> ForecastResult:
    """Produce a 24h-ahead forecast or an honest 'insufficient_data' result."""
    n = len(hourly)
    res = ForecastResult(horizon_hours=horizon, available_hours=n,
                         data_source=data_source)
    res.required_hours = MIN_HOURS_MODEL

    if n < MIN_HOURS_BASELINE:
        res.status = "insufficient_data"
        res.notes.append(
            f"Only {n} hourly buckets - need >= {MIN_HOURS_BASELINE} for even "
            "a baseline forecast. Keep collecting telemetry.")
        return res

    last_ts = hourly.index[-1]

    if n >= MIN_HOURS_MODEL:
        # ML path: retrain on all data (chronological metrics from train_model)
        if retrain:
            metrics = train_model(hourly, model_dir, device_id=device_id,
                                  persist=persist)
            model = metrics.pop("_model", None)
        else:
            metrics = None
            model = None
        if model is None:
            model_path = Path(model_dir) / f"energy_forecast_{device_id}.joblib"
            bundle = joblib.load(model_path)
            model = bundle["model"]
        preds = _recursive_predict(model, hourly, horizon)
        res.model_used = "hgb"
        res.metrics = metrics["test"] if metrics else None
        res.notes.append(
            f"Metrics are on a held-out chronological test split "
            f"(n={metrics['test_n'] if metrics else '?'}); they describe "
            "this dataset only.")
    else:
        preds = _seasonal_naive_predict(hourly, horizon)
        res.model_used = "seasonal_naive"
        res.notes.append(
            f"Only {n} hourly buckets (< {MIN_HOURS_MODEL} needed for the "
            "ML model) - seasonal-naive baseline used instead. Accuracy "
            "is limited; treat as rough estimate.")

    res.points = [
        {"timestamp": (last_ts + timedelta(hours=i + 1)).isoformat(),
         "energy_kwh": round(float(p), 4)}
        for i, p in enumerate(preds)
    ]
    res.status = "ok"
    return res
