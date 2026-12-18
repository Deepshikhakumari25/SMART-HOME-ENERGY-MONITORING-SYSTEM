# Development Setup

## Prerequisites

- Windows + PowerShell (commands below use `py` for Python 3.14; adjust if
  your `python` works)
- Docker Desktop
- PlatformIO Core (`pip install platformio`) — for firmware builds
- Physical hardware (optional for software development)

## 1. Configure secrets

```powershell
copy .env.example .env        # fill in real values
copy firmware\include\secrets.h.example firmware\include\secrets.h  # fill in
```

Both `.env` and `firmware/include/secrets.h` are git-ignored.

## 2. Backend

```powershell
cd backend
py -m pip install -r requirements.txt
$env:PYTHONPATH = "."          # or run from backend/ with tests dir on path
py -m pytest tests -q          # 30 tests, no broker needed
py -m uvicorn app.main:app --reload --port 8000
```

Endpoints: `GET /health`, `GET /api/v1/devices`,
`GET /api/v1/energy/latest`, `GET /api/v1/energy/summary?device_id=...`.

Enable live ingestion: set `MQTT_ENABLED=true` plus broker credentials in
`.env`, then start Mosquitto (step 3).

## 3. MQTT broker (staged)

```powershell
.\scripts\setup-mosquitto.ps1          # generates mosquitto.passwd (once)
docker compose --profile infra up -d  # mosquitto + influxdb only
```

Verify: `docker compose ps` — both should be `healthy`.

## 4. Telemetry simulation (no hardware)

```powershell
py scripts\simulate_telemetry.py --broker localhost --port 1884 `
    --username energy_node --password <pw> --interval 2
```

Or `--dry-run` to print payloads without a broker. Simulated data is
software-only and must never be reported as physical measurement.

## 5. Monitoring stack (optional, staged)

```powershell
# monitoring services depend on infra services, so BOTH profiles are required
docker compose --profile infra --profile monitoring up -d   # adds telegraf + grafana
```

Grafana: http://localhost:3101 (credentials in `.env`). Host ports differ
from container ports on this machine: MQTT 1884→1883, Grafana 3101→3000.

## 6. Firmware

```powershell
cd firmware
pio run            # compile (requires PlatformIO install)
pio run -t upload  # flash via USB
pio device monitor # serial output @115200
```

### OTA

`arduinoOTA` hostname = `DEVICE_ID`. Password auth only (not signed).
Update: `pio run -t upload --upload-port energy-node-001.local` or use the
ArduinoOTA IP. **Recovery**: hold BOOT0/BOOT while resetting → download
mode → `pio run -t upload` over UART.

## Test layers (kept strictly separate)

| Layer | What | Command |
|---|---|---|
| Automated software tests | schema/API/config/decoding-logic | `py -m pytest backend/tests -q` |
| Hardware simulation | `simulate_telemetry.py` publishes fake-but-valid telemetry | see step 4 |
| Physical hardware tests | real meter + ESP32 — PENDING | checklist in IMPLEMENTATION_STATUS |

## Frontend dashboard (Phase 4)

```powershell
cd frontend
copy .env.example .env        # optional; defaults proxy to :8010
npm install
npm run dev                   # http://localhost:5173
npm test                      # vitest component + API tests
npm run build                 # production bundle -> dist/
```

- `VITE_API_URL` — absolute backend origin for production builds.
- Dev proxy forwards `/api/*` and `/health` to `VITE_API_PROXY_TARGET`
  (default `http://127.0.0.1:8010`).
- No secrets in the frontend; all data comes from the public REST API.
- Note: on machines with Application Control policies that block native
  `.node` binaries, `package.json` aliases `rollup` to
  `@rollup/wasm-node` (pure WASM) so Vite/vitest still run.
