# Hardware Validation Checklist

**Every item requires physical hardware. Nothing below has been performed.
Qualified electrician required for all mains work.**

## Before powering on
- [ ] ESP32 DevKit, micro-USB cable, SDM120 meter, isolated RS-485
      transceiver (e.g. MAX485-based isolated module), hookup wire
- [ ] Firmware flashed: `py -m platformio run -t upload` in `firmware/`
- [ ] `firmware/include/secrets.h` created from `.example` (Wi-Fi + MQTT creds)
- [ ] RS-485 wiring: A→A, B→B, GND→GND; ESP32 UART2 RX16/TX17 per config.h
- [ ] Meter powered from mains **by electrician**; ESP32 side isolated

## Bring-up (in order)
- [ ] Serial log shows Wi-Fi connect + MQTT connect, no boot loop
- [ ] `home/energy/v1/node1/status` publishes `online` (check Mosquitto logs)
- [ ] Telemetry arrives on `home/energy/v1/main` — subscribe with
      `mosquitto_sub` to confirm before checking backend
- [ ] Backend `/api/v1/energy/latest` returns the device reading
- [ ] Grafana panel shows live points; HA entities go `unavailable`→value

## Measurement correctness
- [ ] Compare voltage vs meter front display (±2%)
- [ ] Compare current vs clamp meter (±3%)
- [ ] Compare real power vs meter display (±3%)
- [ ] PF sign/magnitude plausible for actual load type
- [ ] Frequency 49–51 Hz (region-dependent)
- [ ] Cumulative kWh increments monotonically; note initial register offset
- [ ] Run a known resistive load (e.g. 1 kW heater) → expect ~1000 W,
      PF ≈ 1.0 — **this is the key real-power sanity test**

## Reliability
- [ ] Unplug RS-485 → status `degraded`, no fabricated zeros in payload
- [ ] Power-cycle meter → node recovers without ESP32 reboot
- [ ] 24 h soak: no watchdog resets, memory stable (`heap` in logs)
- [ ] Wi-Fi outage → reconnects; MQTT broker restart → reconnects
- [ ] LWT: kill ESP32 abruptly → status topic shows `offline` retained

## OTA
- [ ] `pio run -t upload --upload-port <ip>` succeeds with password
- [ ] Bad-image recovery: document actual behavior (expected: serial reflash)

## Safety sign-off
- [ ] No exposed mains on bench; meter in enclosure; strain relief on cables
- [ ] Log all measurements in a validation sheet with timestamps
