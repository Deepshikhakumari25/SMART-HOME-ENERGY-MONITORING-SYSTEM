# Implementation Status

_Last updated: Phase 1 completion. Honest status — nothing here has been
validated against physical hardware._

## Completed (software-verified)

- [x] Project structure, `.env.example`, `.gitignore`
- [x] Firmware source: all required modules (`config.h`, `main.cpp`,
      `energy_meter`, `modbus_manager`, `mqtt_manager`, `wifi_manager`,
      `telemetry_manager`, `ota_manager`, `meter_drivers`)
- [x] Meter abstraction: `IMeterDriver` + `Sdm120Driver` + `Pzem004TV3Driver`
- [x] SDM120 register map implemented per Eastron Modbus Protocol V2.4
      (FC04 input registers, float32 ABCD) — verified against published doc,
      NOT against hardware
- [x] Telemetry JSON builder (schema 1.0), degraded-status handling,
      no fabricated zero readings
- [x] MQTT manager: auth, LWT, retained status, reconnect
- [x] OTA manager: ArduinoOTA password auth (documented as not signed)
- [x] FastAPI backend: config, SQLite storage, `/health`,
      `/api/v1/devices`, `/api/v1/energy/latest`, `/api/v1/energy/summary`
- [x] Pydantic schemas enforcing units & plausibility bounds
- [x] MQTT consumer service (paho optional), InfluxDB writer (optional dep)
- [x] `scripts/simulate_telemetry.py` — hardware-independent simulator
      (payload verified against schema)
- [x] Docker Compose: mosquitto + influxdb (`infra` profile),
      telegraf + grafana (`monitoring` profile), staged startup,
      persistent volumes, healthchecks, restart policies, env secrets
- [x] Mosquitto ACLs (least privilege), password-file generation script
- [x] Telegraf MQTT→InfluxDB config, Grafana provisioning + starter dashboard
- [x] `docker compose config` validated
- [x] **30 automated tests passing** (`backend/tests`)

## Pending / not verified

- [ ] **Firmware compile** — PlatformIO CLI not installed on dev machine;
      code is API-reviewed only. Run `pio run` in `firmware/`.
- [ ] **PZEM-004T v3 register map** — UNVERIFIED per-unit; verify before use.
- [ ] **Physical hardware tests** — none performed; no hardware on hand.
- [ ] Live MQTT end-to-end test (simulator → mosquitto → backend → DB).
- [ ] InfluxDB/Telegraf write path untested against a live stack.
- [ ] Grafana dashboard queries untested against live InfluxDB.
- [ ] Home Assistant integration — Phase 2.
- [ ] OTA recovery procedure documented but untested.
- [ ] `ml/` modules — reserved, empty.
- [ ] `frontend/` — reserved, empty.

## Physical hardware test checklist (when hardware available)

1. Electrician installs SDM120 per `docs/HARDWARE_SAFETY.md`.
2. Confirm meter baud (2400 factory) and address (1); set in `secrets.h`.
3. `pio run -t upload`; monitor serial for `[wifi] connected`,
   `[mqtt] connected`, meter reads.
4. Publish a known load; verify `voltage`≈230 V, `real_power`≈load,
   `energy_kwh` increments correctly (compare vs meter display).
5. Verify MQTT payload in `mosquitto_sub -t 'home/energy/v1/#' -v`.
6. Verify backend stores rows (`GET /api/v1/energy/latest`).
7. Pull power → verify LWT `status:"offline"` retained message.
8. Test OTA update + forced-failure recovery.

## Known limitations

- Single-phase only (SDM120/PZEM). Three-phase needs SDM630 (Phase 2).
- Plain MQTT (no TLS) — acceptable on trusted LAN; add TLS listener for
  untrusted networks.
- OTA is password-auth only, not signed.
- Backend is single-process SQLite; fine for one node, revisit for scale.
- Telegraf and backend-Influx paths can double-write; consolidate in Phase 2.
