# Smart Home Energy Monitoring System

**AI-enabled IoT energy monitoring**: an ESP32 node reads a true-energy
Modbus meter, streams telemetry over authenticated MQTT, persists it,
and serves live dashboards, statistical anomaly detection and
scikit-learn energy forecasting through a FastAPI backend, a React
dashboard, Grafana and Home Assistant.

> **Simulation disclosure**: this project has been developed and
> verified using **simulated IoT telemetry**. ESP32 firmware and SDM120
> Modbus integration have been implemented and firmware compilation
> has been verified. **Physical hardware validation has not yet been
> performed.** See `docs/HARDWARE_VALIDATION_STATUS.md`.
>
> Three distinct data sources are kept strictly separate:
> **live simulator telemetry** (real MQTT pipeline, labelled
> `meter_driver="simulator"`), the **synthetic demonstration dataset**
> (deterministic, isolated, labelled `synthetic_demo`), and **actual
> physical meter readings — not yet available**.

## Problem statement

Utility bills arrive after the fact, and cheap current-only sensors
(SCT-013) cannot distinguish real power from apparent power — they
cannot produce billing-grade kWh. This project builds an end-to-end
pipeline around a **true-energy meter** with correct electrical
semantics throughout: `real_power` in watts, `energy_kwh` as a
cumulative meter register, apparent power (VA) kept strictly separate.

## Key features

- **Firmware** (PlatformIO/Arduino, compiles): modular managers for
  Wi-Fi, Modbus RTU, meter HAL (SDM120 verified map; PZEM-004T v3
  driver included but map unverified), MQTT with LWT, authenticated
  OTA, plausibility checks — never publishes fabricated zeros.
- **MQTT contract v1.0**: versioned JSON topics
  `home/energy/v1/main` + `.../node1/status`; username/password auth,
  per-user ACLs, retained LWT, **TLS listener verified**.
- **FastAPI backend**: Pydantic-validated ingestion, SQLite system of
  record, REST + ML endpoints, honest empty responses.
- **AI energy intelligence** (`/api/v1/ml/*`): hourly resampling that
  treats missing data as missing (never zero), seasonal-naive baseline
  (≥48 h) and HistGradientBoosting forecaster (≥336 h) with
  chronological splits and held-out MAE/RMSE/R², statistical anomaly
  detectors, rule-based recommendations — no invented tariffs.
- **React dashboard**: live metric cards, SVG charts with gaps/tooltips,
  AI-intelligence page, device/system page — dependency-free charts.
- **Grafana + Home Assistant**: provisioned 11-panel dashboard;
  11 MQTT entities with correct units/device classes, stale→unavailable,
  verified alert automations.
- **Ops**: staged Docker profiles, persistent volumes, healthchecks,
  verified backup/restore with sha256 manifests.

## Architecture

![System architecture](assets/diagrams/architecture.svg)

```
SDM120 ──RS-485/Modbus──> ESP32 ──Wi-Fi/MQTT──> Mosquitto
                                              ├─> FastAPI → SQLite (+ML)
                                              ├─> Telegraf → InfluxDB → Grafana
                                              └─> Home Assistant
Simulator (dev only) ──────────────────────────> Mosquitto   [same contract]
```

- [Hardware + software architecture](assets/diagrams/hardware-architecture.svg) (physical vs simulated) · [Hardware wiring detail](assets/diagrams/hardware.svg) · [MQTT data flow](assets/diagrams/mqtt-flow.svg)
- [AI/ML pipeline](assets/diagrams/ml-pipeline.svg) · [Docker deployment](assets/diagrams/deployment.svg)

## Screenshots

| React — Overview | React — AI Intelligence |
|---|---|
| ![Overview](screenshots/LinkedIn/react-overview.png) | ![Intelligence](screenshots/LinkedIn/react-intelligence.png) |

| React — Devices | Grafana dashboard |
|---|---|
| ![Devices](screenshots/LinkedIn/react-devices.png) | ![Grafana](screenshots/LinkedIn/grafana-dashboard.png) |

| FastAPI Swagger | Mosquitto/Grafana login |
|---|---|
| ![Swagger](screenshots/LinkedIn/fastapi-swagger.png) | ![Grafana login](screenshots/LinkedIn/grafana-login.png) |

*Home Assistant entity dashboard screenshot not captured — instance
requires interactive login; see `HARDWARE_VALIDATION_CHECKLIST.md`.
Simulator data is shown — it is not physical meter data.*

## Hardware BOM

| Item | Role |
|---|---|
| ESP32 DevKit | controller (Wi-Fi, UART2, OTA) |
| Eastron SDM120-Modbus | true-energy meter (primary) |
| Isolated RS-485 transceiver | galvanic isolation to mains side |
| USB 5 V supply, enclosure, wiring | ESP32 power & mechanical |

**All mains work requires a qualified electrician.** See
`docs/HARDWARE_SAFETY.md` and `HARDWARE_VALIDATION_CHECKLIST.md`.

## Quick start

```powershell
# 1. Infrastructure (broker + time-series + dashboards)
copy .env.example .env            # fill in secrets
docker compose --profile infra --profile monitoring up -d
# Grafana → http://localhost:3101 (creds in .env)

# 2. Backend API
cd backend; py -m pip install -r requirements.txt
py -m uvicorn app.main:app --port 8010
# Swagger → http://127.0.0.1:8010/docs

# 3. React dashboard
cd frontend; copy .env.example .env; npm install; npm run dev
# → http://localhost:5173 (proxies /api + /health to :8010)

# 4. Simulated telemetry (no hardware needed)
py scripts\simulate_telemetry.py --broker localhost --port 1884 `
    --username energy_node --password <pw> --interval 2
```

### MQTT configuration

Plain MQTT on host port **1884** (container 1883); **TLS on 8886**
(container 8883, verified). Generate certs once:
`.\scripts\setup-mqtt-tls.ps1` — certs are git-ignored.
ESP32 TLS client support is pending firmware work; plain MQTT is
intended for trusted LAN only.

### Home Assistant

Standalone container (not in compose — heavy/optional). Packages in
`home-assistant/packages/` provide 11 MQTT entities + 2 automations;
verified live. See `home-assistant/README.md`.

## AI/ML explanation

- Pipeline: SQLite → dedupe/bounds-check → **hourly resample**
  (`mean(real_power_w)/1000` = kWh per hour). Missing hours stay NaN —
  **never treated as zero consumption**.
- Forecast tiers by history: `<48 h` insufficient · `48–335 h`
  seasonal-naive · `≥336 h` (14 days) HistGradientBoosting on cyclic
  time + lag/rolling features.
- Evaluation: chronological 70/15/15 split; MAE/RMSE/R² computed **only
  on the held-out test split** and persisted with the model artifact.
- Anomalies: robust IQR fences for high consumption, sudden change,
  nighttime usage; stale telemetry flagged as a **communication** issue,
  never an energy anomaly.
- **Demo mode**: the Intelligence page has a Live/Demo toggle. Demo mode
  runs the *same* pipeline on an isolated, deterministic synthetic
  dataset (400 hourly buckets with daily/weekly patterns + 3 injected
  anomalies) served by `/api/v1/ml/demo/*`. It never touches the real
  database, is labelled `SYNTHETIC DEMONSTRATION DATA` everywhere, and
  its metrics describe the generator — **not real-world accuracy**.
- **Data requirement**: reliable ML needs ~14 days of continuous
  telemetry. Current dataset ≈ 1.7 h of simulator data → live endpoints
  honestly report `insufficient_data` (use Demo mode to explore).

## API endpoints

| Endpoint | Purpose |
|---|---|
| `GET /health` | backend liveness |
| `GET /api/v1/devices` | registered devices + status |
| `GET /api/v1/energy/latest` | newest reading per device |
| `GET /api/v1/energy/timeseries` | chart history (stored rows only) |
| `GET /api/v1/energy/summary` | aggregate stats |
| `GET /api/v1/ml/readiness` | data-volume/sufficiency verdict |
| `GET /api/v1/ml/forecast` | 24 h forecast or `insufficient_data` |
| `GET /api/v1/ml/anomalies` | anomaly list w/ expected ranges |
| `GET /api/v1/ml/insights` | rule-based recommendations |
| `GET /api/v1/ml/model` | trained-model test metrics |
| `GET /api/v1/ml/demo/{readiness,forecast,anomalies,insights,model}` | isolated synthetic demo — same pipeline, `data_source:"synthetic_demo"` |

## Security considerations

- Secrets only via `.env` / `secrets.h` / `mosquitto.passwd` / certs —
  all git-ignored; scans clean on every commit.
- MQTT: auth + ACLs + LWT; TLS listener verified (server-side).
- OTA: **password auth only — firmware images are NOT signed**; treat
  as trusted-LAN development feature (see `docs/SECURITY.md`).
- Backend/frontend hold no MQTT or InfluxDB credentials.

## Testing

| Suite | Result |
|---|---|
| Backend pytest | **85/85** (schema, ingestion, ML, leakage, API, demo timestamps/isolation) |
| Frontend vitest | **15/15** (API client, components, states, demo endpoints) |
| TypeScript | `tsc -b` clean |
| Frontend build | `vite build` OK |
| Firmware `pio run` | builds — RAM 15.8 %, flash 62.6 % (compile-verified; PlatformIO run previously executed) |
| Live integration | MQTT→SQLite→API, Telegraf→InfluxDB→Grafana, HA entities/automations, TLS pub/sub, backup verify — all verified |

See `FINAL_ACCEPTANCE_TESTS.md` for the full executed/pending matrix.

## Limitations & pending hardware validation

- **No physical hardware has been tested** — firmware compiles but has
  never run on an ESP32; SDM120 register decoding is doc-verified only.
  Full status: `docs/HARDWARE_VALIDATION_STATUS.md`; checklist:
  `HARDWARE_VALIDATION_CHECKLIST.md`.
- ML accuracy on real household data is unproven (needs ~14 days).
- OTA is unsigned; no rollback/A-B partitions.
- **ADS1115 is not suitable for billing-grade true energy** in this
  design (muxed ADC, no simultaneous V/I) — see `docs/MULTI_CIRCUIT.md`.
- Single device focus; multi-circuit is designed, not implemented.
- Plain HTTP backend (no TLS) — intended for LAN/trusted networks.

## Future improvements

Physical validation & calibration → ESP32 MQTT-TLS client → signed OTA
(ESP-IDF secure boot) → second circuit (SDM120/SDM630) → Isolation
Forest when data volume suffices → tariff-aware savings →
demand-response automation.

## Documentation

`docs/` — architecture, hardware requirements/safety/**validation
status**, firmware,
Modbus config, MQTT protocol, telemetry schema, database design,
development setup, deployment, security, multi-circuit analysis,
ML pipeline. Root — audit docs (`ORIGINAL_REQUIREMENTS_MATRIX.md`,
`REMAINING_WORK.md`, `HARDWARE_VALIDATION_CHECKLIST.md`,
`FINAL_ACCEPTANCE_TESTS.md`), `PROJECT_STATUS.md`.

## License

MIT — see [LICENSE](LICENSE).
