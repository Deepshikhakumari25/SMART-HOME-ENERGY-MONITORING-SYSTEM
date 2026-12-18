# Deployment, Backup & Recovery

## Docker deployment (verified on this machine)

```powershell
# infra only (broker + time-series):
docker compose --profile infra up -d
# monitoring adds Telegraf + Grafana:
docker compose --profile infra --profile monitoring up -d
# Home Assistant is intentionally NOT in compose (heavy, optional):
docker run -d --name energy-homeassistant ...   # see PROJECT_STATUS.md
```

- Staged profiles keep RAM low (~1.9 GB free was sufficient for all).
- All services `restart: unless-stopped`, persistent volumes for
  mosquitto/influxdb data.
- Host ports remapped to avoid conflicts: MQTT `1884`, InfluxDB `8086`,
  Grafana `3101`. Backend runs natively on `8010` (not containerized —
  SQLite file lives on host).

## Backup (verified 2026-12-18)

```powershell
py scripts/backup_energy.py            # -> backups/<UTC timestamp>/
py scripts/backup_energy.py --list
py scripts/backup_energy.py --verify backups/<ts>   # sha256 check
py scripts/backup_energy.py --restore backups/<ts>  # refuses to overwrite
py scripts/backup_energy.py --restore backups/<ts> --force
```

Captures `data/energy.db` via SQLite **online backup API** (consistent
even while backend runs) + `mosquitto.passwd` + `manifest.json` with
sha256 checksums. `backups/` is git-ignored.

## Restore procedure (tested path)

1. Stop backend (`Ctrl+C` on uvicorn).
2. `py scripts/backup_energy.py --restore backups/<ts>` (or `--force`).
3. Restart backend; verify `GET /api/v1/devices` and row counts.
4. InfluxDB/Grafana history: restore via `influx backup`/`influx restore`
   (not yet scripted — bucket is reproducible from MQTT replay only if
   needed; SQLite is the system of record for ML).

## Recovery scenarios

| Failure | Recovery |
|---|---|
| SQLite corrupt/missing | restore latest backup; MQTT replay not possible (QoS0) — accept gap |
| Mosquitto passwd lost | `docker compose exec mosquitto mosquitto_passwd /mosquitto/config/mosquitto.passwd -a <user>` or restore file |
| InfluxDB volume lost | re-provision; historical Grafana data lost (SQLite unaffected) |
| ESP32 bricked by bad OTA | serial reflash `firmware/.pio/build/.../firmware.bin` (see FIRMWARE_ARCHITECTURE.md) |

## Resource budget (this machine: 16.8 GB RAM)

Observed: mosquitto ~10 MB, influxdb ~200 MB, telegraf ~50 MB,
grafana ~150 MB, HA ~400 MB, backend+frontend negligible. All fit in
~1.9 GB free RAM. Do NOT add heavy containers without re-measuring.
