# Firmware test placeholder

The ESP32 firmware cannot run host unit tests without a native build setup
(Arduino/ModbusMaster dependencies). Coverage is provided at the logic
level by `backend/tests/test_meter_decoding.py`, which mirrors the
Modbus float-decode algorithm against mocked register responses.

Hardware-independent end-to-end coverage is provided by
`scripts/simulate_telemetry.py`, which emits schema-1.0 payloads identical
to what `telemetry_manager.cpp` produces.

Physical firmware validation steps are listed in
`docs/IMPLEMENTATION_STATUS.md`.
