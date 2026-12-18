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
- Persist readings (SQLite) behind a validated FastAPI; Telegraf →
  InfluxDB for time-series/Grafana.
- Provide a React dashboard (`frontend/`) plus Grafana via Telegraf →
  InfluxDB, and MQTT entities for Home Assistant.
- AI energy intelligence: hourly resampling, baseline + scikit-learn
  forecasting, statistical anomaly detection, rule-based insights —
  all behind `/api/v1/ml/*` with honest data-readiness gating.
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
- **Frontend**: React 18 + TypeScript + Vite (no chart library — custom
  SVG), vitest component/API tests.
- **ML**: scikit-learn HistGradientBoosting + statistical rules (no
  TensorFlow/PyTorch).

## Working principle

The ESP32 polls the meter over Modbus RTU at a fixed interval, decodes
IEEE-754 float registers per the meter's documented map, validates the
values for plausibility, and publishes only measured fields as JSON to
`home/energy/v1/main`. Communication failures produce a `degraded` status
— never fake zeros. The backend validates payloads against the schema and
stores them; Grafana visualises the InfluxDB time-series.

## Current implementation status

Phases 1–4 implemented: firmware (compiles, hardware-unverified),
FastAPI backend (**59 passing tests**), MQTT simulator, Mosquitto +
InfluxDB + Telegraf + Grafana verified live, Home Assistant MQTT
integration verified live, ML endpoints with honest data gating, and a
React dashboard (`frontend/`, **12 frontend tests passing**).
Details: `PROJECT_STATUS.md`.

## Quick start

```powershell
copy .env.example .env            # fill secrets
cd backend; py -m pip install -r requirements.txt; py -m pytest tests -q
docker compose --profile infra --profile monitoring up -d   # broker+db+telegraf+grafana
# Grafana: http://localhost:3101   (creds in .env)

# React dashboard (separate terminal):
cd frontend; copy .env.example .env
npm install; npm run dev          # http://localhost:5173 -> proxies to :8010

# backend API (separate terminal):
cd backend; py -m uvicorn app.main:app --port 8010
py scripts\simulate_telemetry.py --broker localhost --port 1884 --username energy_node --password <pw>
```

Full guide: `docs/DEVELOPMENT_SETUP.md`.

## Future scope

- Physical hardware validation & calibration (firmware compiles; no
  physical meter/ESP32 tested yet)
- MQTT-TLS, OTA image signing, SDM630 three-phase support
- Demand-response automation, tariff-aware recommendations
