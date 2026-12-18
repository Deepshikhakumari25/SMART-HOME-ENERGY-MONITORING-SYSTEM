# Wokwi ESP32 Simulation

A browser-based simulation layer for the Smart Home Energy Monitoring
System. It runs the **real project firmware** (unmodified sources) on a
simulated ESP32 DevKit, talking to a **virtual Modbus RTU slave** that
emulates the SDM120 register map, and optionally publishing telemetry
to a public MQTT test broker.

> **This is simulation, not hardware validation.** The virtual meter is
> a hand-written Modbus responder — it is NOT an SDM120 and proves
> nothing about real register decoding, wiring, or electrical accuracy.
> See `../docs/HARDWARE_VALIDATION_STATUS.md`.

## What's in this folder

| File | Purpose |
|---|---|
| `diagram.json` | Circuit: ESP32 node + ESP32 virtual meter, UART2 cross-wired (node GPIO17→meter GPIO16, node GPIO16←meter GPIO17, GND) |
| `wokwi.toml` | Two `[[mcu]]` sections pointing at the two built firmware images |
| `meter_slave/` | Tiny PlatformIO project: virtual Modbus RTU slave (see below) |
| `README.md` | This file |

## Build the firmware

Wokwi does not compile code — build first (PlatformIO CLI):

```powershell
# Node firmware (sim credentials baked in via [env:wokwi])
python -m platformio run -d firmware -e wokwi

# Virtual meter slave
python -m platformio run -d wokwi/meter_slave -e esp32dev
```

Outputs consumed by `wokwi.toml`:

- `firmware/.pio/build/wokwi/firmware.bin` (+ `.elf`)
- `wokwi/meter_slave/.pio/build/esp32dev/firmware.bin` (+ `.elf`)

## Run the simulation

- **Wokwi for VS Code** (recommended, supports both boards): open this
  folder (or the repo root containing `wokwi/`), press F1 →
  *Wokwi: Start Simulator*.
- **wokwi.com**: create a new ESP32 project, replace `diagram.json` and
  `wokwi.toml`, and upload the two `.ino`/binary sources per board —
  or use the VS Code extension which handles `[[mcu]]` sections.
- **wokwi-cli**: `wokwi-cli wokwi` — note it may only simulate the
  first board (`node`); the meter slave requires the multi-board-capable
  runners above.

Rebuild → Wokwi reloads the new firmware automatically.

## What the virtual meter does

`meter_slave/src/main.cpp` is a minimal Modbus RTU slave (no libraries):

- UART2 @ **2400 baud 8N1**, slave address **1** (SDM120 factory defaults)
- Answers **FC04 read-input-registers** requests with CRC16-checked
  responses
- Emulates the SDM120 input-register map used by `Sdm120Driver`:
  voltage (0x0000), current (0x0006), active power W (0x000C),
  apparent power VA (0x0012), power factor (0x001E), frequency (0x0046),
  cumulative energy kWh (0x0048) — all float32, ABCD word order
- Values follow a plausible simulated load curve; energy accumulates
  monotonically (~0.42 kWh/h average)
- Any other function code → Modbus exception `0x01` (illegal function)

### Limitations (honest list)

- Hand-rolled responder — covers only the exact requests the firmware
  driver issues (FC04, qty=2, aligned offsets). It is NOT a general
  Modbus slave and NOT register-map verified against a real SDM120.
- No RS-485 transceiver semantics (DE/RE direction control is implicit
  in the point-to-point UART wiring).
- Simulated values only — never report them as measurements.
- Requires Wokwi multi-board support (VS Code extension or wokwi.com);
  `wokwi-cli` headless runs may execute only the first board.

## Networking: Wi-Fi and MQTT

| Path | Status in Wokwi |
|---|---|
| Wi-Fi | Works — virtual open AP `Wokwi-GUEST` (channel 6), full internet via Wokwi gateway |
| NTP | Works — `configTime()` reaches `pool.ntp.org`, so telemetry timestamps are real UTC |
| MQTT → **your local Mosquitto** | **NOT possible** — Wokwi's public gateway cannot reach `localhost`/LAN/`127.0.0.1`/Docker names. Wokwi Private Gateway (paid) or a public broker is required. |
| MQTT → public test broker | Works — `[env:wokwi]` defaults to `broker.hivemq.com:1883`, anonymous |

**Security note:** the public broker is unauthenticated and public.
Simulated telemetry on `home/energy/v1/main` could be observed by anyone
watching that broker — it contains no secrets, but do not reuse this
pattern for real devices. To disable MQTT entirely, point
`MQTT_BROKER` at an unreachable host or leave it and accept reconnect
logs. To use your own broker you'd need Wokwi Private Gateway — not
purchased/enabled for this project.

## Telemetry contract (unchanged)

The node publishes the **same schema v1.0 JSON** as physical firmware:

- `home/energy/v1/main` — telemetry (`device_id="wokwi-energy-node-001"`,
  `meter_driver="sdm120"`, `firmware_version` from config)
- `home/energy/v1/node1/status` — retained status/LWT

`device_id` is deliberately distinct (`wokwi-energy-node-001`) so Wokwi
traffic is identifiable and can never be confused with the Python
simulator (`energy-node-001`, `meter_driver="simulator"`) or future
physical hardware.

## What has actually been verified vs not

**Verified in this repo:**
- `[env:wokwi]` and `meter_slave` compile with PlatformIO (see build log)
- Firmware sources are byte-identical to the production node firmware
  (only `-D` credential overrides + the `WOKWI_SIM` secrets guard)
- Modbus slave logic reviewed against `meter_drivers.cpp` register map

**Requires running Wokwi (not executed here):**
- ESP32 boot, serial output, Wi-Fi association, MQTT connect, live
  Modbus register reads end-to-end

**Cannot be validated without physical hardware:**
- Real SDM120 register decoding, RS-485 wiring, electrical accuracy,
  physical Wi-Fi/MQTT from a real device

## Relation to the rest of the system

```
Python simulator (scripts/simulate_telemetry.py)  -> local Mosquitto -> backend
Wokwi ESP32 + virtual meter                       -> public broker  -> (optional bridge)
Synthetic AI/ML demo dataset                      -> in-memory only, never MQTT/DB
Future physical ESP32 + SDM120                    -> local Mosquitto -> backend
```

Wokwi is an **additional** simulation layer. It does not replace the
Python simulator, does not touch the synthetic demo dataset, and does
not modify any existing MQTT schema, topic, or backend behaviour.
