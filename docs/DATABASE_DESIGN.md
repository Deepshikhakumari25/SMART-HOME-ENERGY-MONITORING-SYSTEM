# Database Design

## SQLite (default, zero-config)

`DATABASE_URL=sqlite:///./data/energy.db` — stdlib `sqlite3`, no ORM.

### `readings` table

| Column | Type | Source field |
|---|---|---|
| id | INTEGER PK | autoincrement |
| device_id | TEXT | `device_id` |
| received_at | TEXT (ISO UTC) | server receive time — authoritative |
| device_timestamp | TEXT | payload `timestamp` (may be absent) |
| schema_version | TEXT | `schema_version` |
| firmware_version | TEXT | `firmware_version` |
| meter_driver | TEXT | `meter_driver` |
| measurement_status | TEXT | `measurement_status` |
| voltage | REAL | `voltage` (V) |
| current | REAL | `current` (A) |
| real_power_w | REAL | `real_power` (**W**) |
| apparent_power_va | REAL | `apparent_power` (**VA**) |
| power_factor | REAL | `power_factor` |
| frequency_hz | REAL | `frequency` (Hz) |
| energy_kwh | REAL | `energy_kwh` (**cumulative** kWh) |
| raw_json | TEXT | full payload for audit |

Index: `(device_id, received_at)`.

### `device_status` table

Latest retained status per device (upserted from status topic).

## InfluxDB (verified live 2026-12-18)

Bucket `energy`. **Telegraf is the single authoritative writer**
(`mqtt_consumer` input → `influxdb_v2` output). The backend
`InfluxWriter` exists but is disabled by default (`INFLUX_ENABLED=false`)
to prevent duplicate points; SQLite remains the backend store.

Actual written schema (verified via Flux query):

- **Measurement**: `mqtt_consumer` (telegraf default; topic is a tag, not
  the measurement name)
- **Tags**: `device_id`, `meter_driver`, `measurement_status`, `topic`,
  `host`
- **Fields** (raw JSON names): `voltage` (V), `current` (A),
  `real_power` (**W**), `apparent_power` (**VA**), `power_factor`,
  `frequency` (**Hz**), `energy_kwh` (**cumulative** kWh), `uptime_ms`,
  `consecutive_errors`, plus string fields `device_name`,
  `firmware_version`, `time_source`
- **Timestamp**: payload `timestamp` when present, else receive time.
- Status-topic payloads share the measurement — always filter
  `topic == "home/energy/v1/main"` for telemetry.

Unit suffixes (`_w`, `_va`, `_hz`) are used in the SQLite schema and were
used by the (now-disabled) backend writer; Telegraf field names follow the
wire contract in `docs/TELEMETRY_SCHEMA.md`.

## Energy semantics — important

- `energy_kwh` is the meter's **cumulative** register. It only increases
  (import direction). Interval consumption = `delta(energy_kwh)` over a
  window, computed at query time — never store it as interval data.
- `real_power` is active power (W). Apparent power (`apparent_power`, VA)
  is stored separately and is NOT used for energy/dashboards-as-consumption.
- Historical `energy_reading` points written by the backend writer before
  2026-12-18 remain in the bucket; new data flows only via Telegraf. Phase 2
  dashboards query `mqtt_consumer` exclusively.
