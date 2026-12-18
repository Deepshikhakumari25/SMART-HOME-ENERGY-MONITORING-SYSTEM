# Original Requirements Matrix — Closure Audit

Audit date: 2026-12-18. Git: `e85f89e` + audit commit.
Legend: ✅ COMPLETE · 🟡 PARTIAL · ⬜ PENDING · 🔧 HARDWARE BLOCKED

## A. Architecture, BOM, electrical safety

| # | Requirement | Implementation | Evidence | Status |
|---|---|---|---|---|
| A1 | Architecture design | SYSTEM_ARCHITECTURE.md; ESP32→MQTT→backend/Telegraf→InfluxDB→Grafana/HA/React | docs + live containers | ✅ |
| A2 | Bill of materials | HARDWARE_REQUIREMENTS.md (ESP32, SDM120, isolated RS-485, wiring) | doc | ✅ |
| A3 | Electrical safety rules | HARDWARE_SAFETY.md — qualified electrician, isolation, no mains exposure | doc | ✅ |
| A4 | Hardware feasibility report | Phase-1 report in PROJECT_STATUS/IMPLEMENTATION_STATUS | docs | ✅ |

## B. Sensor fundamentals, interfacing, signal conditioning

| # | Requirement | Implementation | Evidence | Status |
|---|---|---|---|---|
| B1 | SCT-013 = current-only, not billing kWh | Documented in README/docs; never used for energy | docs | ✅ |
| B1b | True-energy meter provides V/I/P/PF/freq/kWh | SDM120 driver decodes all fields | meter_drivers.cpp + tests | ✅ |
| B2 | Correct Modbus map (no invented addresses) | Eastron V2.4 FC04 float32 ABCD verified vs doc | MODBUS_CONFIGURATION.md, tests | ✅ |
| B3 | Electrical isolation on meter link | Isolated RS-485 transceiver required in BOM/safety docs | HARDWARE_REQUIREMENTS/Safety | ✅ |
| B4 | Signal conditioning | RS-485 transceiver spec'd; no analog front-end needed for Modbus | docs | ✅ |

## C. Calibration & validation

| # | Requirement | Implementation | Evidence | Status |
|---|---|---|---|---|
| C1 | Calibration methodology | Documented in HARDWARE_VALIDATION_CHECKLIST.md (compare vs meter display, tolerance) | this audit | 🟡 doc ready |
| C2 | Validation vs reference | **Cannot run — no hardware** | — | 🔧 |

## D. ESP32 firmware, sampling, MQTT

| # | Requirement | Implementation | Evidence | Status |
|---|---|---|---|---|
| D1 | All 9 required modules | src/*.h/.cpp all present, compile clean | `pio run` success (1eecf31) | ✅ |
| D2 | Wi-Fi mgmt (reconnect/timeout/status) | wifi_manager.cpp | code + compile | 🟡 compiles, unverified on device |
| D3 | Modbus mgr (UART/addr/timeout/CRC) | modbus_manager.cpp, ModbusMaster lib | code + unit tests | 🟡 compiles, unverified on device |
| D4 | Meter HAL abstraction (PZEM/SDM independent) | IMeterDriver + drivers | meter_drivers.cpp | ✅ SDM120; 🟡 PZEM map unverified |
| D5 | MQTT (broker/reconnect/auth/pub/LWT/versioned topics) | mqtt_manager.cpp, topics home/energy/v1/* | code + live Mosquitto tests | ✅ contract verified via simulator+backend |
| D6 | OTA authenticated | ArduinoOTA password auth | ota_manager.cpp | 🟡 password only; unsigned |
| D7 | No fabricated zero readings on comms failure | degraded status, fields omitted | telemetry_manager + schema tests | ✅ |
| D8 | Non-blocking loop, validation, error logs | modular managers, millis-based | code review | 🟡 compile-verified only |
| D9 | Firmware compiled | `pio run` → firmware.bin, 62.6% flash | build log | ✅ |
| D10 | Firmware runs on ESP32 | **never flashed/tested** | — | 🔧 |

## E. MQTT & Home Assistant

| # | Requirement | Implementation | Evidence | Status |
|---|---|---|---|---|
| E1 | Versioned telemetry contract | docs/MQTT_PROTOCOL.md + TELEMETRY_SCHEMA.md, schema_version field | docs + schema tests | ✅ |
| E2 | Auth + ACL + LWT | mosquitto.conf/acl; LWT in firmware | live auth tests | ✅ |
| E3 | HA MQTT entities (11) | packages/energy_mqtt.yaml | live HA 2026.12.2 verified | ✅ |
| E4 | Correct units/device classes | energy→total_increasing, W/V/A/Hz classes | HA entity states verified | ✅ |
| E5 | Stale → unavailable (never zero) | expire_after:120 | verified live | ✅ |
| E6 | High-consumption + offline automations | energy_automations.yaml | both fired live | ✅ |
| E7 | MQTT TLS | listener 8883, certs, verified pub/sub | SECURITY.md + live TLS test | ✅ (server-side; ESP32 client pending) |

## F. Telegraf, InfluxDB, Grafana

| # | Requirement | Implementation | Evidence | Status |
|---|---|---|---|---|
| F1 | Time-series fields/types/tags | telegraf.conf → mqtt_consumer | Flux queries verified | ✅ |
| F2 | Env-var config, no creds in code | compose env + .env | verified | ✅ |
| F3 | Staged Docker startup | profiles infra/monitoring | docker compose verified | ✅ |
| F4 | Persistent volumes, healthchecks, restart | compose | docker ps healthy | ✅ |
| F5 | Grafana dashboard (V/I/P/PF/kWh, device+time filter) | energy-overview.json, 11 panels | /api/ds/query verified all panels | ✅ |
| F6 | Honest missing data | "no data ≠ zero" note + gaps | panel config | ✅ |
| F7 | Single Influx writer | Telegraf sole writer; backend INFLUX_ENABLED=false | verified | ✅ |

## G. Multi-channel / ADS1115

| # | Requirement | Implementation | Evidence | Status |
|---|---|---|---|---|
| G1 | Multi-circuit monitoring design | MULTI_CIRCUIT.md — meter-per-circuit recommended; ADS1115 limitations documented | doc | ✅ design |
| G2 | ADS1115 implementation | analyzed: cannot give true kWh (mux, no simultaneity, PF unknown) | doc | 🟡 documented rejection for billing use |
| G3 | Second circuit hardware | none available | — | 🔧 |

## H. True power / energy semantics

| # | Requirement | Implementation | Evidence | Status |
|---|---|---|---|---|
| H1 | real_power in W, energy_kwh cumulative kWh | schema + DB columns + docs | tests + live API | ✅ |
| H2 | Apparent power never labeled real | separate fields everywhere | schema | ✅ |
| H3 | VAh never labeled Wh | docs + field naming | docs | ✅ |
| H4 | Cumulative vs interval energy distinguished | ML pipeline derives hourly kWh from mean W; UI labels "meter register" | code + UI | ✅ |

## I. Enclosure, OTA, Docker, deployment

| # | Requirement | Implementation | Evidence | Status |
|---|---|---|---|---|
| I1-Enclosure | physical enclosure | safety docs mention; no design | — | 🔧 |
| I2 | OTA auth | password auth implemented | code | 🟡 unsigned |
| I3 | OTA signing/rollback | investigated → ESP-IDF secure boot path documented | SECURITY.md | 🟡 documented, not implemented |
| I4 | Docker deployment | compose verified; DEPLOYMENT.md | live | ✅ |
| I5 | Backup & recovery | backup_energy.py create/list/verify/restore — verified | script run + sha256 PASS | ✅ |
| I6 | Restore test | verify PASS; restore path coded (refuses overwrite) | script | 🟡 restore not executed against live DB (safety) |

## J. AI / ML

| # | Requirement | Implementation | Evidence | Status |
|---|---|---|---|---|
| J1 | Data pipeline (missing/dup/invalid/hourly) | ml/data_pipeline.py | 27 ML tests | ✅ |
| J2 | Missing ≠ zero consumption | NaN preserved, documented | tests | ✅ |
| J3 | Min history documented | 48h baseline / 336h model | ML_PIPELINE.md + readiness API | ✅ |
| J4 | 24h forecast, baseline vs ML | seasonal-naive + HGB | tests on synthetic data | ✅ code; 🔧 real-data accuracy unproven (needs 14d telemetry) |
| J5 | Chronological split, no leakage | 70/15/15 + leakage tests | test_ml_forecast | ✅ |
| J6 | MAE/RMSE/R² on held-out test | metrics persisted | tests + /ml/model | ✅ |
| J7 | Safe artifacts | joblib in git-ignored data/models | verified | ✅ |
| J8 | Insufficient-data handling | status=insufficient_data | live API verified | ✅ |
| J9 | Anomaly detection (4 types) | statistical fences + stale/comms separation | tests + live | ✅ |
| J10 | Isolation Forest optional | deferred until ≥~1000 pts (documented) | ML_PIPELINE.md | 🟡 intentionally deferred |
| J11 | Recommendations, no invented tariffs | rule-based; cost only w/ ENERGY_PRICE_PER_KWH | tests | ✅ |
| J12 | Versioned ML endpoints | /api/v1/ml/{readiness,forecast,anomalies,insights,model} | live verified | ✅ |

## K. React frontend

| # | Requirement | Implementation | Evidence | Status |
|---|---|---|---|---|
| K1 | React+TS+Vite, responsive, sidebar, cards, charts, states, env URL | frontend/ complete | build + 12 tests | ✅ |
| K2 | Live dashboard w/ real API data | Overview page, timeseries endpoint | live :5174 verified | ✅ |
| K3 | AI intelligence UI | Intelligence page, all 5 ML endpoints | live | ✅ |
| K4 | Device/system monitoring | Devices page, /health, /devices | live | ✅ |
| K5 | Frontend tests | vitest 12/12 | run | ✅ |

## L. Process / publication

| # | Requirement | Implementation | Evidence | Status |
|---|---|---|---|---|
| L1 | Git history preserved | 7 commits, clean tree | git log | ✅ |
| L2 | No secrets committed | .gitignore + scans each commit | verified | ✅ |
| L3 | Screenshots | not captured | — | 🟡 checklist in FINAL_ACCEPTANCE_TESTS |
| L4 | GitHub publication | local repo only; no remote configured | — | ⬜ user action required |
| L5 | Deployment docs | DEVELOPMENT_SETUP + DEPLOYMENT + README | docs | ✅ |

## Summary

- ✅ COMPLETE: 41
- 🟡 PARTIAL: 12 (mostly "compiles but hardware-unverified" or documented-but-not-implemented security items)
- ⬜ PENDING: 1 (GitHub publication — needs user remote)
- 🔧 HARDWARE BLOCKED: 5 (physical validation, calibration, 2nd circuit, enclosure, firmware-on-device)

**Overall software completion ≈ 85%; full system completion cannot be
claimed until hardware validation occurs.**
