# Hardware Validation Status

**Status: PHYSICAL VALIDATION PENDING — nothing below has been performed
on real hardware.**

This project is a **software-simulated end-to-end IoT energy monitoring
prototype**. ESP32 firmware source and the SDM120 Modbus driver are
implemented and the firmware **compiles** (PlatformIO), but no ESP32 has
ever been flashed, booted, or connected to a meter. All telemetry
currently flowing through the system originates from
`scripts/simulate_telemetry.py` (labelled `meter_driver="simulator"`)
or from the isolated synthetic demo dataset — **never from a physical
SDM120**.

> **Safety:** all mains-voltage work (meter installation, RS-485 wiring
> to the meter, enclosure work) must be performed by a **qualified
> electrician**. See `docs/HARDWARE_SAFETY.md` and
> `HARDWARE_VALIDATION_CHECKLIST.md`.

## Hardware architecture

```
                    MAINS SIDE (electrician only)
 ┌──────────────────────────────────────────────────────┐
 │  House mains L/N/PE                                   │
 │        │                                              │
 │   SDM120 ENERGY METER  (Eastron, true-energy,          │
 │   Modbus RTU slave @ 2400 baud, factory addr 1)       │
 └────────┼─────────────────────────────────────────────┘
          │ Modbus RTU (RS-485 A/B/GND)
 ┌────────┼─────────────────────────────────────────────┐
 │  ISOLATED RS-485 TRANSCEIVER (galvanic isolation)      │
 └────────┼─────────────────────────────────────────────┘
          │ UART (RX/TX per firmware config)
 ┌────────┼─────────────────────────────────────────────┐
 │  ESP32 DevKit (5 V USB powered, Wi-Fi)                │
 │   Wi-Fi Manager · MQTT Manager (auth + LWT) ·         │
 │   Modbus Manager · Meter HAL (SDM120 map) · OTA       │
 └────────┼─────────────────────────────────────────────┘
          │ Wi-Fi / MQTT (Mosquitto, user ACLs, TLS verified)
 ┌────────┼─────────────────────────────────────────────┐
 │  SOFTWARE SIDE (verified running)                     │
 │   Mosquitto ─┬─ FastAPI backend ── SQLite (system of   │
 │              │                 record) + ML pipeline  │
 │              ├─ Telegraf ── InfluxDB ── Grafana        │
 │              └─ Home Assistant (MQTT entities)         │
 │   React dashboard ── REST API only                    │
 └──────────────────────────────────────────────────────┘
          │
   AI/ML INTELLIGENCE: hourly resample → forecast
   (seasonal-naive ≥48 h, HistGradientBoosting ≥336 h)
   → statistical anomaly detection → recommendations
```

Diagram source: `assets/diagrams/hardware-architecture.svg`
(conceptual wiring only — no invented pin numbers beyond the
firmware's configured UART pins, no electrical specs).

## Component descriptions

| Component | Role | Status |
|---|---|---|
| Eastron SDM120-Modbus | Whole-home true-energy meter (V, I, W, PF, Hz, cumulative kWh) via Modbus RTU | Driver implemented, **not connected** |
| Isolated RS-485 transceiver | Galvanic isolation between mains-side meter and ESP32 | **Not purchased/connected** |
| ESP32 DevKit | Controller: Wi-Fi, UART2 Modbus, MQTT, OTA | Firmware compiles; **never flashed** |
| Mosquitto broker | Authenticated MQTT pub/sub, ACLs, TLS listener | Running in Docker, verified |
| FastAPI backend | Ingestion, SQLite, REST + ML API | Running, tested |
| Telegraf → InfluxDB → Grafana | Time-series monitoring stack | Running, verified |
| Home Assistant | MQTT entities + automations | Running, verified |
| React dashboard | Live metrics + AI Intelligence UI | Running, tested |
| `scripts/simulate_telemetry.py` | Publishes contract-identical telemetry labelled `simulator` | Running (dev only) |
| `app/ml/demo_data.py` | Deterministic 400-bucket synthetic series for demo mode | Tested; isolated from live DB |

## Connection overview (planned — not yet wired)

- Meter ↔ transceiver: RS-485 A→A, B→B, GND→GND (per installer manual).
- Transceiver ↔ ESP32: UART at the baud/address configured in
  `firmware/src/config.h` / `secrets.h` (`METER_UART_BAUD`,
  `METER_MODBUS_ADDRESS` — SDM120 factory defaults 2400 baud, addr 1).
- ESP32 ↔ Mosquitto: Wi-Fi → MQTT 1883 (trusted LAN) or TLS 8883/8886.
- Everything downstream of Mosquitto is software-only and already
  verified with simulator traffic.

## Required components (BOM)

- ESP32 DevKit, micro-USB cable, 5 V supply
- Eastron SDM120-Modbus (or compatible Modbus RTU energy meter)
- Isolated RS-485 transceiver module
- Enclosure, wiring, strain relief — **mains connections by a
  qualified electrician only**

## Physical validation checklist

See `HARDWARE_VALIDATION_CHECKLIST.md` for the full itemised list.
Highlights: firmware flash + boot, MQTT `online` status, telemetry on
the contract topic, backend/Grafana/HA visibility, measurement
comparison vs meter display and a known resistive load, 24 h soak,
LWT offline behaviour, OTA upload.

## What IS verified today

- Firmware compilation (PlatformIO/Arduino) — RAM/flash budget OK.
- Simulator → MQTT → backend → SQLite → REST API.
- Telegraf → InfluxDB → Grafana panels.
- Home Assistant MQTT entities + automations.
- Backend pytest **85/85**, frontend vitest **15/15**, `tsc` clean,
  Vite production build OK.
- Synthetic demo forecasting/anomaly pipeline (isolated, labelled).

## What is NOT verified

- ESP32 physical flashing and boot.
- SDM120 Modbus register decoding against a real meter.
- RS485 physical communication.
- Any actual electrical measurement (voltage/current/power/kWh).
- Physical Wi-Fi/MQTT from the device.
- Real-world forecasting accuracy (needs ~14 days of real telemetry).
