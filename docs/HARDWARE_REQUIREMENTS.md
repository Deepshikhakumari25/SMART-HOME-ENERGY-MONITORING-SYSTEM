# Hardware Requirements

## Bill of materials (Phase 1)

| Item | Qty | Notes |
|---|---|---|
| ESP32 DevKit | 1 | Main controller; Wi-Fi + UART2 for RS-485 |
| SDM120-Modbus meter | 1 | Eastron single-phase DIN-rail meter (primary choice) |
| RS-485 transceiver module | 1 | e.g. MAX485 / isolated USB-RS485; MUST be isolated from logic side where possible |
| 5V/2A PSU for ESP32 | 1 | DevKit onboard regulator |
| Enclosure + DIN rail | 1 | Meter is DIN-rail mount |
| Probe wires, terminal blocks | – | Sensor side only |

## Alternatives / expansion

| Item | Status | Notes |
|---|---|---|
| PZEM-004T v3 | Supported (driver present) | Modbus RTU variant; register map UNVERIFIED per unit — see docs/MODBUS_CONFIGURATION.md |
| SCT-013-050 CT | Optional | Current ONLY — cannot compute real kWh or power factor; do not feed into energy dashboards as Wh |
| SDM630 | Phase 2 | Three-phase Modbus meter; same abstraction pattern |
| Isolated RS-485 (e.g. ADM2582-based) | Recommended | Galvanic isolation between mains-side meter and ESP32 logic |

## Electrical notes

- The SDM120/PZEM measures mains quantities. The meter's RS-485 port is a
  low-voltage signal interface, but the meter itself is wired into the
  mains distribution board.
- **All mains wiring must be done by a qualified electrician.** This
  project does not instruct students to expose or handle mains conductors.
- Prefer an isolated RS-485 transceiver between the meter and ESP32.
- Keep ESP32 logic side at 3.3 V logic; most RS-485 modules are 5 V
  tolerant — check level compatibility.

## Software toolchain

- PlatformIO Core + `espressif32` platform (Arduino framework)
- Python 3.11+ for the backend (developed on 3.14)
- Docker Desktop for Mosquitto/InfluxDB/Telegraf/Grafana
