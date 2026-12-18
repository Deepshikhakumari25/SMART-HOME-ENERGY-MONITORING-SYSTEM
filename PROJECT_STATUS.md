# Project Status — Phase 2 (in progress)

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

## Phase 2C — Home Assistant: CONFIGURED (runtime pending)

- `homeassistant` MQTT user added (read-only ACL `home/energy/v1/#`),
  passwd regenerated, Mosquitto restarted healthy; authenticated subscribe
  verified live.
- HA package: 11 MQTT entities (voltage V, current A, real_power W,
  apparent_power VA, power_factor, frequency Hz, energy_kwh kWh
  total_increasing, firmware/driver/uptime/errors sensors) + connectivity
  binary_sensor driven by retained status + LWT.
- Correct units/device classes per HA conventions; `expire_after: 120` →
  unavailable (not fake zeros) on stale data.
- Automations: high-consumption (>threshold 5 min, template trigger) and
  device-offline (5 min) alerts via persistent_notification.
- YAML validated; **HA instance itself not run** — entity verification in
  UI pending.

## Phase 2 summary

- 2A Telegraf→InfluxDB: VERIFIED live (single writer, backend influx off)
- 2B Grafana dashboard: VERIFIED via API (datasource health OK, query data)
- 2C Home Assistant: configured + broker auth verified; HA runtime pending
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
