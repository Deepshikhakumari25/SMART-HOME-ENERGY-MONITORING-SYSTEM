# Project Status — Live Intelligence Investigation (2026-12-18)

## Findings (live mode, no demo)
- **stale_telemetry root cause**: telemetry publisher (simulator) had
  stopped ~45 min; last reading 15:11:54Z vs now ~15:55Z → age 2430–2612 s
  > 600 s threshold. **Genuine communication gap — detector CORRECT.**
  The `observed` value is the staleness AGE IN SECONDS (not power/energy);
  expected range 0–600 s is the freshness SLO. Classification
  `is_communication_issue=true` is technically correct.
- **Action**: restarted `simulate_telemetry.py` (the project's real MQTT
  publisher, labelled `meter_driver="simulator"`). Telemetry resumed:
  readings 612→671+, `telemetry_age_seconds` now ~0.5 s.
- **Post-restart**: anomalies endpoint returns 0 anomalies — stale flag
  cleared itself once fresh data arrived. No suppression applied.

## Improvements (additive, no threshold changes)
- `/api/v1/ml/readiness` now returns `last_reading_at`,
  `telemetry_age_seconds`, `hours_remaining_baseline`,
  `hours_remaining_model` (live: 4/48 → 44 h remaining; 4/336 → 332 h).
- Intelligence readiness card shows exact last-telemetry timestamp +
  "X h remaining" per tier.
- Thresholds UNCHANGED: 24 h insights / 48 h baseline / 336 h model.

## Verified live API state
readiness: 4 hourly buckets, coverage 80% (1 missing hour honestly
reported), forecast=insufficient_data, insights=empty (<24 buckets),
model=unavailable — all honest.

Tests: backend 67/67, frontend 12/12, tsc clean, build OK.

---

# Project Status — Demo Mode + Intelligence Dashboard (2026-12-18)

## Implemented + verified
- **stale_telemetry investigated**: GENUINE — simulator not running;
  last reading ~32 min old > 600 s threshold. Detector correct, kept.
- **Real bug found & fixed**: `demo_data` used `date_range(freq="-1h")`
  + `argmin` on signed timedeltas → generated FUTURE dates and injected
  anomalies at series start. Fixed with explicit start/end range and
  abs()-based nearest-index.
- **Demo mode (isolated)**: `ml/demo_data.py` — deterministic 400-bucket
  synthetic series (daily/weekly patterns + 3 injected anomalies at
  fixed clock hours). `/api/v1/ml/demo/{readiness,forecast,anomalies,
  insights,model}` — never touches DB, `persist=False`, every response
  labelled `synthetic_demo`.
- **Intelligence UI**: Live/Demo toggle, readiness progress bars
  (forecast baseline /48 h, insights /24 h, model /336 h), severity
  badges, demo banner everywhere, model status display.
- **Tests**: backend 67/67 (8 new demo tests incl. isolation + live
  honesty), frontend 12/12, tsc clean, vite build OK.
- **Screenshots**: intelligence-live-insufficient, intelligence-demo
  (full page), intelligence-demo-forecast — real captures.

Caveats: demo metrics describe the synthetic generator only; live ML
still awaits ~14 days real telemetry.

---

# Project Status — Closure Audit (2026-12-18)

## Audit deliverables created
- `ORIGINAL_REQUIREMENTS_MATRIX.md` — every original requirement graded
  (41 ✅ / 12 🟡 / 1 ⬜ / 5 🔧 hardware-blocked; ≈85% software complete)
- `REMAINING_WORK.md` — prioritised P0–P4 backlog
- `HARDWARE_VALIDATION_CHECKLIST.md` — physical test procedures
- `FINAL_ACCEPTANCE_TESTS.md` — executed vs pending acceptance tests

## New implementations this round (all verified)
- **MQTT TLS**: `listener 8883` active, host port `8886`, local CA +
  server certs via `scripts/setup-mqtt-tls.ps1` (certs git-ignored).
  **Verified live**: paho pub/sub over `tls://localhost:8886` with CA
  verification + auth. Plain 1883 listener retained for LAN/devices
  without TLS client support. ESP32 TLS client = pending firmware work.
- **Backup/restore**: `scripts/backup_energy.py` — SQLite online backup
  + mosquitto.passwd + sha256 manifest; `--list/--verify/--restore`.
  Create + verify PASS executed.
- **Docs**: `docs/SECURITY.md` (TLS + OTA signing investigation),
  `docs/MULTI_CIRCUIT.md` (ADS1115 analysis — cannot give true kWh;
  meter-per-circuit recommended), `docs/DEPLOYMENT.md`.

## Still NOT done (honest)
- No physical hardware validation of any kind
- OTA firmware signing/rollback (documented path: ESP-IDF secure boot)
- ESP32-side MQTT TLS client
- GitHub publication (no remote — user action)
- Real-data ML accuracy (needs 14 days telemetry)

---

# Project Status — Phase 4 UI Polish

## Phase 4 polish — VERIFIED (2026-12-18)

- **3000 W chart mystery explained (not a bug)**: last-500-timeseries
  window = 13:18–13:38 UTC, which is entirely the Phase-2 HA
  high-consumption verification burst (real MQTT payloads with
  real_power=3000 W — legitimately stored, not fabricated now). The
  metric card shows the newest reading (~350 W, post-test). Historical
  data was NOT modified. Mitigation: charts now display an explicit
  "window" label (first→last timestamp + reading count) so context is
  visible; x-axis time labels added.
- **LineChart upgraded**: nice-number Y ticks + gridlines, first/mid/
  last X time labels, hover tooltip (nearest point, value+unit+time),
  dots for sparse series (<60 pts), gaps still render as gaps, null→"—".
- **Cumulative energy**: verified honest — register sits at 12.0/12.5
  kWh steps; subtitle clarifies "meter register (not interval use)".
- **Responsive**: added ≤900 px (single-column charts, wrapped topbar)
  and ≤760 px (metric grid, table scroll) rules; dark theme preserved.
- **Tests**: frontend 12/12, backend 59/59, `tsc` clean, `vite build` OK.

---

# Project Status — Phase 4: Dashboard

## Phase 4A–4F — IMPLEMENTED + TESTED (2026-12-18)

React 18 + TS + Vite dashboard in `frontend/` (empty dir before; chose the
spec'd stack). Dependency-free SVG charts — no chart library.

- **Pages**: Energy Overview (6 metric cards, device + range selectors,
  power & cumulative-energy charts), AI Intelligence (readiness badge,
  forecast chart/insufficient state, anomalies table, insights,
  model metrics), Devices & System (health, device status, last-seen).
- **Honesty**: null/NaN → "—" + "no data", never zero; gaps render as
  gaps in charts; insufficient ML data explains the 336 h requirement.
- **New backend endpoint** (additive): `GET /api/v1/energy/timeseries`
  for chart history — returns only stored rows.
- **Env issue found & fixed**: Windows Application Control blocks native
  `.node` binaries (rollup, sklearn ext) → aliased `rollup` to
  `@rollup/wasm-node`; documented in DEVELOPMENT_SETUP.md.
- **Tests**: frontend 12/12 vitest pass; backend 59/59 pass; `vite build`
  OK (158 kB bundle); dev server live-verified through proxy on :5174.

Caveats: visual check via browser preview (user-side); simulator data
only — no physical meter attached.

---

# Phase 3: AI Energy Intelligence

## Phase 3A–3E — IMPLEMENTED + TESTED (2026-12-18)

New package `backend/app/ml/` (data_pipeline, forecasting, anomalies,
recommendations) + `models/ml_schemas.py` + 5 endpoints under `/api/v1/ml/`.

- **Data pipeline**: SQLite readings → dedupe/bounds-check → hourly
  resample (mean W → kWh). Missing hours = NaN, never zero. Verified live:
  611 raw readings → 3 hourly buckets → honest `insufficient_data`.
- **Forecasting**: seasonal-naive baseline (≥48h) + HistGradientBoosting
  (≥336h), cyclic time + lag/rolling features, chronological 70/15/15
  split, MAE/RMSE/R² on held-out test only, joblib artifacts in
  git-ignored `data/models/`.
- **Anomalies**: robust IQR fences for high consumption, sudden change,
  nighttime usage + stale-telemetry flagged as communication issue.
- **Insights**: rule-based recommendations; cost estimates ONLY with
  configured `ENERGY_PRICE_PER_KWH` (never invented).
- **Tests**: 57/57 pass (30 prior + 27 new: pipeline, leakage, splits,
  insufficient-data, invalid telemetry, API).
- **Live API verified** on real DB: readiness/forecast/anomalies/insights/
  model all return honest responses.

Caveats: only ~1.7h of real (simulated) telemetry exists — ML model has
NOT trained on real data; metrics in tests are from synthetic fixtures.
IsolationForest deferred until ≥~1000 hourly points. sklearn 1.9.1/pandas/
joblib declared in requirements.txt.

---

# Phase 2 (verified)

## Phase 2A — Telegraf + InfluxDB: VERIFIED

- `docker compose --profile infra --profile monitoring up -d` — all 4
  services up (monitoring profile requires infra profile flag due to
  depends_on; documented in DEVELOPMENT_SETUP.md).
- Telegraf 1.31.3 connected to Mosquitto, subscribed `home/energy/v1/#`.
- Verified live: simulator → Mosquitto → Telegraf → InfluxDB.
  Measurement `mqtt_consumer`, tags `device_id/meter_driver/
  measurement_status/topic/host`, raw JSON field names.
- **Single-writer architecture**: backend `InfluxWriter` disabled
  (`INFLUX_ENABLED=false`); verified new points land only in
  `mqtt_consumer`, not `energy_reading`. SQLite ingestion unaffected
  (`/api/v1/energy/latest` still returns fresh data).
- Historical `energy_reading` points (pre-2A) remain in bucket.

## Phase 2B — Grafana: VERIFIED (API level)

- Dashboard `energy-overview` provisioned: 11 panels — last-seen,
  meter-error stat, real power, voltage, current, power factor, cumulative
  energy, consumption trend (kWh delta of cumulative register), frequency,
  apparent power; honest "no data ≠ zero" note panel.
- Device-wise filter: templating variable `device` (Flux `tagValues` on
  `device_id`, include-All). Time-range: Grafana time picker (default 6h).
- Fixed: datasource `uid` pinned to `InfluxDB-Energy`; added missing
  `INFLUXDB_*` env vars to grafana service (was causing
  "missing organization" 500s); health check now `OK — 3 buckets found`.
- Verified via `/api/ds/query`: Flux query returned real_power=338.7.
- Visual browser check pending (http://localhost:3101).

## Phase 2C — Home Assistant: VERIFIED LIVE (2026-12-18)

HA Container `2026.12.2` run locally (`energy-homeassistant`, port 8123,
config in git-ignored `home-assistant/.runtime/`). Onboarding completed via
API; MQTT integration added via config-flow API (broker `mosquitto:1883`,
user `homeassistant`, on `energy-monitor_energy-net`).

**Verified:**
- All 11 MQTT entities live with real simulator values and correct units/
  device classes (V/A/W/VA/Hz/kWh energy+total_increasing/ms duration).
- `binary_sensor.energy_node_online` = connectivity, follows retained
  status + LWT (verified OFF on manual offline publish, ON on restore).
- **High-consumption automation FIRED**: last_triggered 13:34:38Z after
  real_power=3000W > 2000W threshold for 5 min; logbook confirms action
  executed ("real_power=3000.0 W for >5 min").
- **Offline automation FIRED**: last_triggered 13:21:12Z after
  binary_sensor off > 5 min.
- **Stale → unavailable VERIFIED**: sensors showed `unavailable` ~120s
  after telemetry stopped (expire_after), never fake zeros; recovered on
  new data.
- persistent_notification actions ran without errors (notifications show
  in HA UI bell; they do not create /api/states entities in HA 2026.12).

**Fixed during verification:**
- Package include structure (domain keys must be top-level in package
  files, not double-nested) — caught by real HA config validation.
- `consecutive_errors` template spam → `.get(...,0)` (field absent on ok
  payloads).
- Two real config errors found only because HA actually ran.

**HA runtime caveats:** test instance is a standalone container (not in
docker-compose); onboarding user `owner` is a local test account; entity
IDs verified via API but dashboard/cards not visually checked.

## Phase 2 summary

- 2A Telegraf→InfluxDB: VERIFIED live (single writer, backend influx off)
- 2B Grafana dashboard: VERIFIED — all 10 data panels queried via
  /api/ds/query with live data, device filter returns energy-node-001,
  datasource health OK; visual browser check optional
- 2C Home Assistant: VERIFIED LIVE — entities, units, both automations,
  stale→unavailable all tested against running HA 2026.12.2
- Backend regression: 30/30 tests pass
- Not started: AI/ML, frontend (per instructions)

---

# Phase 1.5: Git + Firmware Compilation

_Verified: 2026-12-18 on Windows (Docker Desktop, Python 3.14.6,
PlatformIO Core 6.2.0)._

## Git initialization

- `git init -b main` — repository created at project root.
- Initial commit: **`e20673a`** — "Phase 1: project foundation, firmware,
  backend, and verified runtime" (61 files).
- Staging reviewed before commit: no `.env`, `secrets.h`, `mosquitto.passwd`,
  `__pycache__`, `.pio/`, `data/`, or credential literals staged.
- `.gitignore` covers env files, secrets, venvs, PlatformIO build dirs,
  Docker volumes, DBs, logs, OS/IDE files. Nested ignore covers
  `mosquitto.passwd`.
- Secret scan of staged diff: clean (only variable names like
  `$MQTT_PASSWORD`, no literals).

## PlatformIO / firmware compilation

- PlatformIO Core **6.2.0** installed via `py -m pip install platformio`
  (safe user-level install; `pio` shim not on PATH — use
  `py -m platformio run`).
- `platformio.ini`: espressif32@6.5.0, esp32dev, Arduino framework.
- **`pio run` SUCCEEDED** — `firmware.bin` produced; RAM 15.8%,
  Flash 62.6% (820,361 / 1,310,720 bytes).

### Genuine compile errors found and fixed

1. `SoftwareSerial.h` missing — ESP32 Arduino core has no SoftwareSerial;
   switched `modbus_manager` to `HardwareSerial Serial2` (UART2, RX16/TX17).
2. `ArduinoOTA.setUsername()` does not exist on ESP32 Arduino core —
   removed; password-only auth retained (documented limitation).
3. ModbusMaster 2.0.1 API: `begin(slaveId, stream)` arg order; no runtime
   timeout setter (library constant 2000 ms used).
4. Dangling-pointer warnings in `wifi_manager` (`String::c_str()` of
   temporaries) — fixed with cached mutable Strings.

## Regression verification

- Backend tests: **30/30 PASS** (`py -m pytest backend/tests -q`).
- Running services untouched: `energy-mosquitto` + `energy-influxdb`
  healthy; backend API responding on :8010.

## Remaining hardware validation tasks

- Flash `firmware/.pio/build/esp32dev/firmware.bin` to a physical ESP32
  (`py -m platformio run -t upload`) and verify serial boot + Wi-Fi +
  MQTT connect against the live broker.
- Attach SDM120 via isolated RS-485; verify Modbus reads match the meter
  display (voltage/current/power/energy_kwh).
- Verify LWT offline status, OTA update + recovery, and physical-install
  safety checklist in `docs/IMPLEMENTATION_STATUS.md`.
- Telegraf/Grafana (`--profile monitoring`) still unverified live.

---

# Phase 1 Runtime Verification (previous)

_Verified: 2026-12-18 on Windows (Docker Desktop, Python 3.14.6)._

## Verified components (actually tested live)

| Component | Result | Evidence |
|---|---|---|
| Backend unit tests | PASS — 30/30 | `py -m pytest backend/tests -q` |
| FastAPI app import/startup | PASS | `/health` → `{"status":"ok"}` on :8010 |
| Mosquitto container | PASS — healthy | auth required, ACLs enforced, pub/sub verified |
| Mosquitto password file | PASS | 4 users (energy_node, energy_backend, telegraf, admin) |
| InfluxDB container | PASS — healthy | `/health` → `status:pass`, bucket `energy` created |
| Telemetry simulator → Mosquitto | PASS | retained status + 3 telemetry msgs received by subscriber |
| Backend MQTT ingestion → SQLite | PASS | `/api/v1/energy/latest` returned real stored reading; `/summary` aggregates correct |
| Backend → InfluxDB writer | PASS | Flux query returned `real_power_w` point with correct tags |
| Docker Compose staged profiles | PASS | `infra` profile up; `monitoring` not yet started |
| Secret hygiene | PASS | `.env`, `secrets.h`, `mosquitto.passwd` git-ignored; repo-wide secret scan clean; **note: workspace is not a git repo yet** |

## Issues found and fixed during verification

1. **Port conflicts** — host ports 1883/3000/3001/3002/3100 already bound by
   other projects' containers. Fixed: Mosquitto `1884→1883`, Grafana
   `3101→3000` in `docker-compose.yml`; docs/`.env.example` updated.
2. **Mosquitto crash-loop** — `mosquitto.passwd` created mode 600 root;
   broker runs as `mosquitto` user → `chmod 644` applied.
3. **Mosquitto healthcheck failure** — `$SYS` topics aren't covered by ACL
   `#`; switched healthcheck to `mosquitto_pub` probe.
4. **InfluxDB healthcheck failure** — image has `curl`, not `wget`; fixed.
5. **`setup-mosquitto.ps1` bug** — `mosquitto_passwd -c` truncated the file
   per user; only first user survived. Fixed: `-c` only for first user.
6. **Backend token env mismatch** — Settings expects `INFLUX_TOKEN`, compose
   uses `INFLUXDB_TOKEN`; added `INFLUX_TOKEN` to `.env`/`.env.example`.
7. **Misleading log** — Influx write exceptions were logged as "rejected
   payload"; fan-out errors now logged separately in `mqtt_consumer.py`.
8. **`.gitignore` gap** — added `secrets.h` pattern.

## Failed / not verified components

- **Firmware compilation** — PlatformIO CLI not installed; C++ is
  API-reviewed only, never compiled.
- **Firmware hardware behavior** — no ESP32/meter attached; nothing on the
  Modbus/UART/Wi-Fi path has run.
- **Telegraf + Grafana** — `monitoring` profile not started; configs
  unverified against live stack.
- **PZEM-004T v3 register map** — unverified per-unit.
- **Home Assistant, frontend, ml/** — empty, Phase 2.

## Pending components

- `git init` + first commit (repo is not under version control yet)
- PlatformIO install + `pio run` compile check
- `docker compose --profile monitoring up -d` + Grafana dashboard check
- Physical hardware test checklist (`docs/IMPLEMENTATION_STATUS.md`)
- MQTT-TLS, OTA signing, SDM630 (Phase 2)

## Exact commands for the next step

```powershell
# 1. Version control (first time only)
git init; git add -A; git commit -m "Phase 1: foundation + verified runtime"

# 2. Firmware compile check (requires: pip install platformio)
cd firmware; pio run

# 3. Monitoring stack (optional, staged - adds ~2 containers)
cd ..; docker compose --profile monitoring up -d
# Grafana: http://localhost:3101  (creds in .env)

# 4. Live pipeline demo (broker + backend already running)
# backend:  PYTHONPATH=backend py -m uvicorn app.main:app --port 8010
# simulator:
py scripts\simulate_telemetry.py --broker localhost --port 1884 `
    --username energy_node --password <MQTT_PASSWORD from .env> --interval 2
```

## Currently running

- `energy-mosquitto` (healthy, :1884), `energy-influxdb` (healthy, :8086)
- Backend uvicorn on `127.0.0.1:8010` with MQTT ingestion + Influx writes on
- DB: `./data/energy.db`
