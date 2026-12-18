# Final Acceptance Tests — procedures & current results

Run these to accept the system. ✅ = executed & passed on 2026-12-18,
⬜ = pending (usually needs hardware or user action).

## Automated software tests

| Test | Command | Result |
|---|---|---|
| Backend unit+API+ML | `cd backend; py -m pytest tests -q` | ✅ 59/59 |
| Frontend unit/component | `cd frontend; npx vitest run` | ✅ 12/12 |
| Frontend typecheck+build | `npm run build` | ✅ 160 kB bundle |
| Firmware compile | `cd firmware; py -m platformio run` | ✅ firmware.bin (RAM 15.8%, flash 62.6%) |
| Compose config | `docker compose --profile infra --profile monitoring config -q` | ✅ |

## Live integration tests (executed)

| Test | Evidence | Result |
|---|---|---|
| Mosquitto auth+ACL | simulator pub/sub with energy_node creds | ✅ |
| MQTT→backend→SQLite | /energy/latest returned stored rows | ✅ |
| Telegraf→InfluxDB | Flux query returned real_power points | ✅ |
| Grafana panels | /api/ds/query all 10 data panels, 0 errors | ✅ |
| HA entities (11) | states API live values + correct classes | ✅ |
| HA stale→unavailable | sensors unavailable ~120 s after silence | ✅ |
| HA high-consumption automation | fired at >2000 W/5 min (logbook) | ✅ |
| HA offline automation | fired on retained offline status | ✅ |
| ML endpoints honest gating | readiness/forecast return insufficient_data on 3 hourly buckets | ✅ |
| MQTT TLS pub/sub | paho over tls://:8886 with ca.crt | ✅ |
| Backup create+verify | sha256 manifest PASS | ✅ |

## Acceptance tests still pending

| Test | Blocker |
|---|---|
| ESP32 on-device boot/MQTT/Modbus | hardware |
| Measurement accuracy vs meter display | hardware + electrician |
| 14-day telemetry → real ML metrics | time + hardware |
| OTA update/recovery on device | hardware |
| Restore drill on live DB | optional, can run anytime |
| GitHub publication | user must create remote |
| Screenshots for README | can capture from running :5174 anytime |

## Screenshot checklist (for README)
- [ ] Grafana dashboard with live panels (`localhost:3101`)
- [ ] React Overview with metric cards + charts (`localhost:5174`)
- [ ] React Intelligence page (readiness/forecast/anomalies)
- [ ] HA energy dashboard/entities
- [ ] MQTT TLS connection log or `docker ps` healthy list
