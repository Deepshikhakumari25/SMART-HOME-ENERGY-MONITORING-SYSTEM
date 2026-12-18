# System Architecture

## Overview

```
                 +------------------+
                 |   SDM120 meter  |  (Modbus RTU over RS-485, isolated)
                 +--------+---------+
                          | UART2 (RX=16, TX=17)
                 +--------v---------+
                 |   ESP32 DevKit   |  firmware/src/*
                 |  Wi-Fi + MQTT    |
                 +--------+---------+
                          | MQTT :1883 (auth)
            +-------------+--------------+
            |                            |
   +--------v--------+          +--------v--------+
   |    Mosquitto    |          |  FastAPI       |
   |  (broker, ACLs) |          |  backend/app   |
   +--------+--------+          +--------+--------+
            |                            |
   +--------v--------+          +--------v--------+
   |    Telegraf     |          |  SQLite (dev)  |
   +--------+--------+          +--------+--------+
            |                            |
   +--------v--------+          +--------v--------+
   |    InfluxDB     |<---------+  (optional     |
   +--------+--------+           Influx writer)  |
            |
   +--------v--------+
   |    Grafana      |
   +-----------------+
```

## Layers

1. **Sensing layer** — SDM120 (primary) or PZEM-004T v3 energy meter on an
   isolated RS-485 segment. SCT-013-050 CT is optional for current-only
   monitoring and CANNOT produce billing-grade energy.
2. **Edge layer** — ESP32 firmware: Wi-Fi manager, Modbus manager, meter
   driver abstraction, telemetry builder, MQTT client, OTA.
3. **Transport** — Mosquitto MQTT broker with per-user ACLs and retained
   status / Last Will.
4. **Application layer** — FastAPI backend: schema validation (Pydantic),
   SQLite persistence, REST API, optional MQTT consumer thread and InfluxDB
   writer.
5. **Analytics layer** — Telegraf (MQTT→InfluxDB) and/or backend InfluxDB
   writer, Grafana dashboards. ML modules (`ml/`) are reserved for Phase 2.

## Data flow

Meter → Modbus RTU → ESP32 decode → plausibility validation → JSON telemetry
→ MQTT `home/energy/v1/main` → Mosquitto → backend consumer (SQLite +
optional InfluxDB) and/or Telegraf → InfluxDB → Grafana.

## Design rules enforced in code

- `real_power` is always watts (W); `apparent_power` is VA — never mixed.
- `energy_kwh` is cumulative meter energy, not interval consumption.
- Failed sensor reads never publish fabricated zeros; degraded status is
  reported instead.
- Secrets only via `secrets.h` / `.env` — never in source.
