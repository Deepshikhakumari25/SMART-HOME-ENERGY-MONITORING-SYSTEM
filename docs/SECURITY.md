# Security Posture — MQTT TLS, Credentials, OTA

## MQTT transport security

| Mode | Status | Notes |
|---|---|---|
| Plain MQTT (1883→host 1884) | **ENABLED, verified** | username/password + per-user ACLs; LAN-trusted only |
| MQTT over TLS (8883→host 8886) | **ENABLED, verified** | TLS 1.2, server auth via local CA; `require_certificate false` (no mutual TLS) |

**Verified 2026-12-18**: paho client connected to `tls://localhost:8886`
with `ca.crt` verification, authenticated as `energy_node`, and completed
a pub/sub round-trip on `home/energy/v1/#`.

### Enabling TLS

Already enabled in this repo: `listener 8883` block is active in
`mosquitto.conf`, port `8886:8883` mapped in compose, certs mounted ro.

```powershell
.\scripts\setup-mqtt-tls.ps1   # regenerate CA + server certs if needed
# certs land in infrastructure/mosquitto/certs/ (git-ignored - private keys!)
docker compose --profile infra up -d mosquitto
```

Client config: `tls://<host>:8886`, `cafile=ca.crt`, same username/password.
ESP32: `mqtt_manager` would need `setInsecure()` OFF + `setCACert()` —
**firmware TLS client support is PENDING** (currently plain MQTT only).

### Credential handling

- All secrets via `.env` / `secrets.h` / `mosquitto.passwd` — all
  git-ignored; verified clean in every commit.
- Mosquitto users are least-privilege (see `infrastructure/mosquitto/config/acl`).
- `mosquitto.passwd` is backed up by `scripts/backup_energy.py`.

## OTA security — honest status

| Feature | Status |
|---|---|
| Password authentication | IMPLEMENTED (`ArduinoOTA.setPassword`) |
| Transport encryption | PENDING — ArduinoOTA is HTTP; run only on trusted LAN or behind VPN |
| Signed firmware images | **NOT IMPLEMENTED** — ArduinoOTA cannot verify signatures |
| Rollback / A/B partitions | NOT IMPLEMENTED — failed flash can brick until serial recovery |

### Investigation notes (for future work)

- **ESP-IDF secure boot v2 + signed app images** is the correct path for
  production signing; requires migrating OTA from ArduinoOTA to
  `esp_https_ota` with `esp_secure_cert` verification.
- **ArduinoCloud / ESP32-C3 secure OTA**: not applicable to DevKit flow.
- **Cheap mitigation available now**: publish firmware SHA-256 over MQTT
  status topic and have backend flag mismatches; plus keep a known-good
  `firmware.bin` (already produced by `pio run`) for serial reflash.
- Serial recovery procedure documented in `docs/FIRMWARE_ARCHITECTURE.md`.

Until signed OTA exists, treat OTA as **development convenience on a
trusted network only**.
