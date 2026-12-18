# Modbus Configuration

## Bus settings

| Parameter | SDM120 (factory) | PZEM-004T v3 (typical) |
|---|---|---|
| Physical layer | RS-485 half-duplex | TTL UART or RS-485 module |
| Baud | **2400** 8N1 | 9600 8N1 (varies by clone) |
| Slave address | 1 | 1 |
| Function codes | FC03 (config), FC04 (measurements) | FC03 |
| Response timeout | 1000 ms (firmware) | 1000 ms |

Set `METER_UART_BAUD` and `METER_MODBUS_ADDRESS` in `secrets.h` or via
`-D` flags to match the physical meter — the SDM120 default of 2400 baud is
a common integration failure point.

## SDM120 register map (Modbus Protocol V2.4 — VERIFIED against Eastron doc)

All measurements are 32-bit IEEE-754 floats in **input registers (FC04)**,
most-significant-word first (ABCD). 0-based offsets below.

| Offset | Parameter | Unit |
|---|---|---|
| 0x0000 | Voltage L-N | V |
| 0x0006 | Current | A |
| 0x000C | Active power | W → `real_power` |
| 0x0012 | Apparent power | VA → `apparent_power` |
| 0x001E | Power factor | – |
| 0x0046 | Frequency | Hz |
| 0x0048 | Import active energy | kWh → `energy_kwh` (cumulative) |
| 0x0156 | Total active energy | kWh (import+export per meter config) |

Source: Eastron "SDM120 Modbus Protocol Implementation V2.4" /
SDM120_CT_MID Modbus Protocol Manual.

## PZEM-004T v3 register map — UNVERIFIED

The driver implements the commonly published v3 layout (FC03 holding
registers, float32 voltage/current/power/PF/frequency, uint32 Wh energy at
0x0012, low-word-first). **PZEM clones ship different firmwares with
different maps.** Confirm against your unit's documentation before use;
the plausibility checks will reject grossly wrong decodes but subtle
errors (e.g. swapped energy word order) require manual verification.

## Decoding rules

- Floats: two registers, big-endian bytes, high word first. `wordOrder=1`
  swaps words for meters using CDAB layout.
- CRC16 is handled inside ModbusMaster; transaction errors surface via
  `ModbusManager::lastError()`.
- Energy: SDM120 reports cumulative kWh directly as float — do NOT
  integrate power to compute it, and do NOT confuse it with interval energy.
