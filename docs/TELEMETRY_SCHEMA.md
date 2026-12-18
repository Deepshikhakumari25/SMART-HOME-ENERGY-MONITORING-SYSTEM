# Telemetry Schema (v1.0)

Canonical contract shared by firmware (`telemetry_manager.cpp`), the Python
simulator (`scripts/simulate_telemetry.py`), backend validation
(`app/models/schemas.py`), and Telegraf mapping.

## Topic

`home/energy/v1/main` — telemetry
`home/energy/v1/node1/status` — retained device status

## Telemetry fields

| Field | Type | Unit | Required | Notes |
|---|---|---|---|---|
| `schema_version` | string | – | yes | `"1.0"` |
| `device_id` | string | – | yes | e.g. `energy-node-001` |
| `device_name` | string | – | no | human label |
| `firmware_version` | string | – | no | semver |
| `meter_driver` | string | – | no | `sdm120`, `pzem004t_v3`, `simulator` |
| `timestamp` | string | – | no* | ISO-8601 UTC; absent if `time_source=uptime` |
| `time_source` | string | – | no | `ntp` \| `uptime` |
| `uptime_ms` | int | ms | no | node uptime |
| `wifi` | bool | – | no | link state at send time |
| `measurement_status` | string | – | yes-ish | `ok` \| `degraded` |
| `consecutive_errors` | int | – | no | meter comms error count |
| `voltage` | float | **V** | measured-only | L-N voltage |
| `current` | float | **A** | measured-only | line current |
| `real_power` | float | **W** | measured-only | ACTIVE power — never apparent |
| `apparent_power` | float | **VA** | measured-only | apparent power — never fed to energy dashboards as Wh |
| `power_factor` | float | – | measured-only | signed per meter convention |
| `frequency` | float | **Hz** | measured-only | |
| `energy_kwh` | float | **kWh** | measured-only | CUMULATIVE imported energy — not interval energy |

*If `time_source` is `uptime`, consumers should timestamp on receipt.

## Example

```json
{
  "schema_version": "1.0",
  "device_id": "energy-node-001",
  "device_name": "Main Energy Monitor",
  "firmware_version": "1.0.0",
  "meter_driver": "sdm120",
  "timestamp": "2026-12-18T10:00:00Z",
  "time_source": "ntp",
  "uptime_ms": 123456,
  "wifi": true,
  "measurement_status": "ok",
  "voltage": 230.4,
  "current": 4.35,
  "real_power": 977.5,
  "apparent_power": 1002.24,
  "power_factor": 0.975,
  "frequency": 50.0,
  "energy_kwh": 12.45
}
```

## Status payload (retained topic)

```json
{
  "schema_version": "1.0",
  "device_id": "energy-node-001",
  "status": "online",
  "wifi": true,
  "mqtt": true,
  "meter_errors": 0,
  "meter_error": "",
  "timestamp": "2026-12-18T10:00:00Z"
}
```

`status` ∈ `online | degraded | offline` (offline via LWT).

## Versioning rules

- `schema_version` major bump = breaking change → new topic `v2`.
- Additive optional fields stay on `v1`.
- Consumers MUST ignore unknown fields (`extra="allow"` in Pydantic).
