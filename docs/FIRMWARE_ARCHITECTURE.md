# Firmware Architecture

PlatformIO project (`firmware/platformio.ini`), ESP32 DevKit, Arduino
framework. Modular single-purpose classes coordinated by `main.cpp`.

## Module map

| File | Responsibility |
|---|---|
| `src/config.h` | All compile-time configuration; secrets via optional `secrets.h` (see `include/secrets.h.example`) or `-D` build flags. Never hardcode credentials. |
| `src/main.cpp` | Setup/loop orchestration; non-blocking poll order: Wi-Fi → OTA → MQTT → meter → publish. |
| `src/wifi_manager.*` | STA connection, connect timeout, periodic reconnect, one-shot NTP sync. |
| `src/modbus_manager.*` | SoftwareSerial UART, ModbusMaster wrapper, FC03/FC04 reads, float32/uint32 decode with word-order option, error strings. |
| `src/energy_meter.*` | `IMeterDriver` HAL, `EnergyMeter` poller, plausibility validation, consecutive-error tracking, last-known-good retention. |
| `src/meter_drivers.*` | `Sdm120Driver` (Eastron V2.4 map, FC04) and `Pzem004TV3Driver` (UNVERIFIED map, FC03). Factory `createMeterDriver()`. |
| `src/mqtt_manager.*` | PubSubClient wrapper: connect/reconnect, auth, LWT on status topic, versioned topics. |
| `src/telemetry_manager.*` | Builds schema-1.0 JSON via ArduinoJson; omits unmeasured fields; ISO-8601 timestamp when NTP synced. |
| `src/ota_manager.*` | ArduinoOTA with hostname + password auth (NOT signed firmware — see below). |

## Key behaviours

- **Non-blocking loop**: meter polls on `METER_READ_INTERVAL_MS`; Wi-Fi and
  MQTT reconnect on their own intervals; NTP sync is bounded (~5 s once).
- **Validation**: decoded samples pass plausibility checks (voltage 80–300 V,
  current ±100 A, PF ±1.5, frequency 40–70 Hz, energy ≥ 0). Invalid samples
  are never published as zeros; `measurement_status:"degraded"` is sent.
- **LWT**: broker publishes `{"status":"offline"}` on the retained status
  topic if the node drops ungracefully.

## OTA security note

ArduinoOTA provides **password authentication only**. It is not a signed
image mechanism. Treat the OTA port as trusted-LAN-only. A recovery path:
if an OTA update fails, hold BOOT while resetting to enter download mode
and reflash via `pio run -t upload`. Recovery procedure is documented in
`docs/DEVELOPMENT_SETUP.md`.

## Verification status

Code is written against Arduino/ESP32 APIs but has **not been compiled** on
the dev machine (PlatformIO CLI not installed). Compile with:

```
pip install platformio
cd firmware
pio run
```

Hardware validation is pending — see `docs/IMPLEMENTATION_STATUS.md`.
