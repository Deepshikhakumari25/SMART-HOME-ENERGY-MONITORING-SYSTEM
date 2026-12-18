# Remaining Work — prioritised

Ordered by dependency and risk. Nothing here is claimed done.

## P0 — Hardware validation (unblocks everything physical)
1. Flash `firmware/.pio/build/esp32dev/firmware.bin` to ESP32 DevKit
   (PlatformIO installed: `py -m platformio run -t upload`).
2. Wire SDM120 over isolated RS-485 per HARDWARE_SAFETY.md — **qualified
   electrician only**.
3. Verify on-device: boot, Wi-Fi join, MQTT connect, Modbus readings vs
   meter display (±2% tolerance), LWT offline behavior, OTA update +
   recovery, 24 h soak test.
4. Collect ≥14 days (336 h) of real telemetry → ML model auto-trains;
   re-check `/api/v1/ml/model` metrics on real data.

## P1 — Security hardening (software, no hardware needed)
5. ESP32 MQTT-TLS client (`setCACert` + `tls://`), since server-side TLS
   is verified — needs firmware change + `ca.crt` provisioning on device.
6. Signed OTA: migrate to ESP-IDF `esp_https_ota` + secure boot, or
   interim SHA-256 firmware-hash check published over MQTT status.
7. Mutual TLS (`require_certificate true`) once client certs are issued.

## P2 — Operations
8. Execute a real `--restore` drill (current test only verified checksums).
9. Script InfluxDB backup (`influx backup`) if Grafana history matters.
10. Scheduled backups (Task Scheduler/cron) — currently manual.

## P3 — Features deferred by design
11. Isolation Forest anomaly model — enable when ≥~1000 hourly buckets.
12. Multi-circuit: second SDM120 or SDM630 + firmware `circuit_id`
    (design in MULTI_CIRCUIT.md); ADS1115 only as apparent-power estimator.
13. Tariff-aware recommendations — set `ENERGY_PRICE_PER_KWH` when known.
14. Demand-response automation (HA side is ready for more automations).

## P4 — Publication
15. GitHub remote + push (user action — no remote configured).
16. Screenshot set for README (checklist in FINAL_ACCEPTANCE_TESTS.md).

## Explicitly NOT remaining
- ~~MQTT TLS server~~ done+verified · ~~backup tooling~~ done+verified ·
  ~~frontend~~ done · ~~ML pipeline~~ done (awaits real data) ·
  ~~Grafana/HA~~ done+verified
