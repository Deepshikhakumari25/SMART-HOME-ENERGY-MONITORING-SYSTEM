# Home Assistant Integration

MQTT-based integration for the energy node. HA runs **separately** from the
Docker Compose stack (it is not part of `docker-compose.yml` — install it
as an OS service, HA OS, or container of your choice).

## Files

| File | Purpose |
|---|---|
| `configuration.yaml` | Entry point; loads the packages below |
| `packages/energy_mqtt.yaml` | MQTT sensors + connectivity binary_sensor |
| `packages/energy_helpers.yaml` | Tunable threshold helpers |
| `packages/energy_automations.yaml` | High-consumption + offline alerts |

## Entities created (all schema v1.0)

| Entity | Unit | device_class / state_class |
|---|---|---|
| `sensor.energy_node_voltage` | V | voltage / measurement |
| `sensor.energy_node_current` | A | current / measurement |
| `sensor.energy_node_real_power` | W | power / measurement |
| `sensor.energy_node_apparent_power` | VA | measurement (no class — VA is not a HA power-class unit) |
| `sensor.energy_node_power_factor` | – | measurement |
| `sensor.energy_node_frequency` | Hz | frequency / measurement |
| `sensor.energy_node_energy_kwh` | kWh | energy / **total_increasing** (cumulative register) |
| `sensor.energy_node_firmware` | – | – |
| `sensor.energy_node_meter_driver` | – | – |
| `sensor.energy_node_uptime_ms` | ms | duration / measurement |
| `sensor.energy_node_meter_errors` | – | measurement |
| `binary_sensor.energy_node_online` | – | connectivity (from retained status + LWT) |

All sensors use `expire_after: 120` — when telemetry stops they show
**unavailable**, never a stale or fabricated value.

## Setup

1. Ensure the broker is running: `docker compose --profile infra up -d`.
2. In HA: **Settings → Devices & Services → Add Integration → MQTT**
   - Host: broker address (e.g. `localhost` or the compose host)
   - Port: **1884** (host port on this dev machine; container is 1883)
   - Username: `homeassistant` — Password: `MQTT_PASSWORD` from `.env`
     (read-only ACL on `home/energy/v1/#`)
3. Copy this directory's contents into your HA config directory
   (`configuration.yaml` + `packages/`).
4. Restart HA. Entities appear under the "Energy Monitor" area.

## Alerts included

- **High consumption**: `real_power` (W, active power) above
  `input_number.energy_high_power_threshold` (default 2000 W) for 5 min →
  persistent notification + logbook entry.
- **Device offline**: connectivity sensor off for 5 min → notification.
  Driven by the retained status topic and MQTT Last Will.

Wire `notify.*` services into the automation actions for push alerts.

## Verification status

- YAML syntax validated locally.
- `homeassistant` MQTT user created, ACL verified — authenticated subscribe
  to `home/energy/v1/#` confirmed against live Mosquitto.
- **HA runtime NOT verified** — no Home Assistant instance was run on this
  machine. Entity IDs/units follow HA conventions but should be confirmed
  in the HA UI after first load.
