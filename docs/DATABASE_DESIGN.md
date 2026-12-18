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

## InfluxDB (optional, time-series)

Bucket `energy` (created by compose init). Measurement `energy_reading`:

- **Tags**: `device_id`, `meter_driver`, `measurement_status`
- **Fields** (float): `voltage`, `current`, `real_power_w`,
  `apparent_power_va`, `power_factor`, `frequency_hz`, `energy_kwh`,
  `uptime_ms`, `consecutive_errors`
- **Timestamp**: payload `timestamp` if present else receive time.

Field names carry units (`_w`, `_va`, `_hz`) so W and VA can never be
confused at query time.

## Energy semantics — important

- `energy_kwh` is the meter's **cumulative** register. It only increases
  (import direction). Interval consumption = `delta(energy_kwh)` over a
  window, computed at query time — never store it as interval data.
- `real_power_w` is active power. Apparent power (`apparent_power_va`) is
  stored separately and is NOT used for energy/dashboards-as-consumption.
- Two write paths exist (backend `InfluxWriter` and Telegraf). They may
  double-write the same logical points under the same measurement with
  different tag sets; pick ONE as authoritative for dashboards or dedupe
  in queries. Phase 2 will consolidate.
