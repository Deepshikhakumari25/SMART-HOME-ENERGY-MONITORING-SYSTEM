# MQTT Protocol

Broker: Mosquitto (`docker-compose.yml`, profile `infra`). Authentication
required (`allow_anonymous false`), per-user ACLs in
`infrastructure/mosquitto/config/acl`.

## Topic naming

Versioned hierarchy: `home/<domain>/v<major>/<node>`

| Topic | Direction | Retained | Purpose |
|---|---|---|---|
| `home/energy/v1/main` | node → broker | no | Telemetry payload (schema 1.0) |
| `home/energy/v1/node1/status` | node → broker | **yes** | Device status; LWT publishes `status:"offline"` here |
| `home/energy/v1/commands/#` | backend → node | – | Reserved for Phase 2 commands |

Bump `v1` → `v2` for breaking contract changes; additive fields keep `v1`.

## Payload conventions

- JSON, UTF-8, `schema_version:"1.0"`.
- `timestamp`: ISO-8601 UTC (`YYYY-MM-DDTHH:MM:SSZ`) when NTP synced;
  `time_source:"uptime"` means the node has no wall clock — consumers should
  use broker receive time.
- `device_id` identifies the node (`energy-node-001`).
- Missing measurement fields indicate "not measured", never zero-fill.
- `measurement_status`: `ok` | `degraded`.

## Error handling

- Broker unreachable → node retries every `MQTT_RECONNECT_INTERVAL_MS`.
- Unparseable/invalid payloads are dropped by consumers with a warning log —
  publishers must conform to `docs/TELEMETRY_SCHEMA.md`.
- LWT guarantees an `offline` status even on ungraceful disconnect.

## Credentials

ESP32 uses `MQTT_USERNAME`/`MQTT_PASSWORD` (user `energy_node`, write-only
to its topics). Backend uses `energy_backend`, Telegraf uses `telegraf`.
Generate `mosquitto.passwd` via `scripts/setup-mosquitto.ps1`.
