# ML Pipeline — Energy Intelligence (Phase 3)

Lightweight, honest ML layer over the existing telemetry store.
**No TensorFlow/PyTorch** — scikit-learn `HistGradientBoostingRegressor`
plus transparent statistical rules. All code in `backend/app/ml/`.

## Data flow

```
SQLite readings (received_at, real_power_w, ...)
  -> load_readings()        parse timestamps (UTC)
  -> clean_readings()       dedupe timestamps, bounds-check, drop NaT
  -> resample_hourly()      mean(real_power_w)/1000 -> energy_kwh per hour
  -> forecast / anomalies / insights
```

Source of truth for ML is the **backend SQLite store** (`readings`
table). InfluxDB/Telegraf remains the Grafana path; the two are
independent by design (Telegraf is the sole Influx writer; SQLite is the
backend/ML store).

## Honesty rules (enforced in code + tests)

- **Missing hours are NaN, never zero.** `resample_hourly` emits only
  hours that contain data; gaps stay gaps.
- **Cumulative `energy_kwh` is never used as interval consumption.**
  Hourly energy = mean real power (W) over the hour / 1000.
- **Duplicate timestamps** keep the last received row; **invalid values**
  (outside plausibility bounds) are nulled and counted in the report.
- **Stale telemetry is a communication issue**, flagged
  `is_communication_issue=true` — never reported as an energy anomaly.
- **No invented tariffs.** Cost estimates appear only when
  `ENERGY_PRICE_PER_KWH` is explicitly configured.

## Data readiness (minimum history)

| Tier | Hourly buckets | Model used |
|---|---|---|
| Insufficient | < 48 h | none — `status: insufficient_data` |
| Baseline | 48–335 h | seasonal-naive (same hour yesterday) |
| ML model | ≥ 336 h (14 days) | HistGradientBoostingRegressor |

Check `/api/v1/ml/readiness` for the live verdict. As of 2026-12-18 the
store holds ~1.7 h of simulator data → correctly reports insufficient.

## Forecasting (`ml/forecasting.py`)

- Features: cyclic hour/day-of-week, lag 1h/24h/168h, rolling means —
  all shifted so **no future data leaks** (verified by test).
- Chronological 70/15/15 train/val/test split — never shuffled.
- Metrics (MAE/RMSE/R²) computed on the **held-out test split only** and
  persisted next to the joblib artifact in `data/models/` (git-ignored).
- Multi-step forecasts are recursive; lag features consume predictions.
- HGB handles NaN natively, so missing hours degrade gracefully.

## Anomalies (`ml/anomalies.py`)

Robust fences (Q3 ± 1.5·IQR — no normality assumption):

- `high_consumption` — hourly kWh above upper fence
- `sudden_change` — hour-over-hour delta above delta fence
- `nighttime_usage` — consumption 00:00–05:59 UTC above upper fence
- `stale_telemetry` — no readings for > `ML_STALE_SECONDS` (default 600s)

IsolationForest is intentionally disabled until ≥ ~1000 representative
hourly points exist; the statistical layer is fully transparent.

## Recommendations (`ml/recommendations.py`)

Rule-based insights citing their data basis: peak period, nighttime
share, variability, anomaly follow-up, data maturity. Savings estimates
only with configured tariff.

## API (all under `/api/v1`)

| Endpoint | Purpose |
|---|---|
| `GET /ml/readiness` | data volume/coverage/sufficiency verdict |
| `GET /ml/forecast?horizon=24` | forecast points or `insufficient_data` |
| `GET /ml/anomalies?hours=168` | anomaly list w/ expected ranges |
| `GET /ml/insights` | recommendations |
| `GET /ml/model` | trained-model metrics/artifact info |

## Reproduce / retrain

```powershell
cd backend
py -m pytest tests -q                      # 57 tests incl. ML suite
# live: uvicorn app.main:app --port 8010  then GET /api/v1/ml/forecast
# (auto-trains + saves artifact once >=336 hourly buckets exist)
```

## Demo mode (isolated synthetic data)

`/api/v1/ml/demo/*` mirrors the live endpoints but runs on a
deterministic in-memory series (`ml/demo_data.py`, 400 hourly buckets,
daily+weekly shape, 3 injected anomalies). Guarantees:

- **Never touches SQLite/InfluxDB** — generated per request.
- **Never persists artifacts** — `train_model(persist=False)`.
- Every response carries `data_source="synthetic_demo"` and the UI shows
  a `SYNTHETIC DEMONSTRATION DATA` banner.
- Demo metrics describe the generator only — not real-world accuracy.

Live mode remains the default; the frontend toggle switches datasets.

## Known limitations

- Forecast skill on real household data is unproven — current metrics come
  only from synthetic test fixtures; live model will train after ~2 weeks
  of telemetry.
- Single device assumed; multi-device needs per-device series handling.
- No weather/calendar features; tariff is a single flat optional value.
- Recursive 24h forecasts accumulate error — treat day-2+ values as
  low-confidence.
