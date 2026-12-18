# Smart Home Energy Monitoring System

An IoT-based system that measures real electrical consumption in a home,
transports the data over MQTT, stores it, and prepares the ground for
dashboards, automation, and AI-driven energy analytics.

## Problem statement

Homeowners typically cannot see *where* and *how much* energy is being
consumed in real time. Utility bills arrive after the fact, and cheap
current sensors (e.g. SCT-013) cannot distinguish real power from apparent
power — leading to misleading "energy" numbers. This project builds a
reliable, honest measurement pipeline using a true-energy Modbus meter.

## Objectives

- Measure voltage, current, **real power (W)**, apparent power (VA),
  power factor, frequency, and cumulative energy (kWh) with an ESP32 node.
- Transmit telemetry over authenticated MQTT using a versioned JSON
  contract.
- Persist readings (SQLite now, InfluxDB for time-series) behind a
  validated FastAPI.
- Provide Grafana dashboards via Telegraf → InfluxDB.
- Stay honest: no fabricated readings, correct units everywhere, and a
  clear separation between simulation and physical measurement.

## Architecture

See `docs/SYSTEM_ARCHITECTURE.md`. In short:

```
SDM120 meter --RS-485/Modbus--> ESP32 --Wi-Fi/MQTT--> Mosquitto
                                                  --> FastAPI -> SQLite (+InfluxDB)
                                                  --> Telegraf -> InfluxDB -> Grafana
```

## Hardware

ESP32 DevKit + Eastron **SDM120-Modbus** meter (primary) or PZEM-004T v3
(driver included, map unverified). Optional SCT-013-050 for current-only
monitoring — it cannot produce real kWh. All mains work requires a
qualified electrician; see `docs/HARDWARE_SAFETY.md`.

## Software stack

- **Firmware**: PlatformIO, Arduino framework, PubSubClient, ArduinoJson,
  ModbusMaster — modular managers (Wi-Fi, Modbus, meter HAL, MQTT, OTA,
  telemetry).
- **Backend**: Python 3.11+, FastAPI, Pydantic v2, SQLite (stdlib),
  optional paho-mqtt consumer and InfluxDB writer.
- **Infrastructure**: Docker Compose — Mosquitto, InfluxDB, Telegraf,
  Grafana with staged startup profiles.

## Working principle

The ESP32 polls the meter over Modbus RTU at a fixed interval, decodes
IEEE-754 float registers per the meter's documented map, validates the
values for plausibility, and publishes only measured fields as JSON to
`home/energy/v1/main`. Communication failures produce a `degraded` status
— never fake zeros. The backend validates payloads against the schema and
stores them; Grafana visualises the InfluxDB time-series.

## Current implementation status

Phase 1 foundation is implemented: full firmware source (compile pending
PlatformIO install), working FastAPI backend with **30 passing tests**,
MQTT simulator, and staged Docker configuration. **No physical hardware
has been tested.** Details: `docs/IMPLEMENTATION_STATUS.md`.

## Quick start

```powershell
copy .env.example .env            # fill secrets
cd backend; py -m pip install -r requirements.txt; py -m pytest tests -q
.\scripts\setup-mosquitto.ps1     # once
docker compose --profile infra up -d
py scripts\simulate_telemetry.py --broker localhost --username energy_node --password <pw>
```

Full guide: `docs/DEVELOPMENT_SETUP.md`.

## Future scope (Phase 2+)

- Physical hardware validation & calibration
- Home Assistant integration, `frontend/` dashboard
- ML anomaly detection / forecasting (`ml/`)
- SDM630 three-phase support, OTA image signing, MQTT-TLS
- Alerting rules, demand-response automation
