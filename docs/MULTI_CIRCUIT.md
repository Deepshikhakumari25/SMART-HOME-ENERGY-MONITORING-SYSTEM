# Multi-Circuit Monitoring & ADS1115 — Analysis and Expansion Design

## What the original requirement asks

Multi-channel/multi-circuit monitoring with ADS1115 considerations —
i.e. watch several household circuits, not just the main feed.

## Hard truth about ADS1115

ADS1115 is a **16-bit, 4-channel ADC for analog voltages** (±6.144 V,
860 SPS max). It measures *voltage*, not power. To get real energy per
circuit you need **simultaneous voltage AND current** plus power-factor
knowledge. Options ranked by correctness:

| Approach | Gives real kWh? | Verdict |
|---|---|---|
| ADS1115 + SCT-013 current transformers only | **No** — current×voltage assumes PF=1 | Reject for billing-grade use |
| ADS1115 measuring both V and I waveforms, compute P=VI·cosφ in firmware | Partial — needs accurate simultaneous sampling + phase calibration | Possible but error-prone; ADS1115 single ADC muxes channels (not truly simultaneous) |
| **One SDM120 per circuit** (current design) | **Yes** — true-energy Modbus meter per circuit | Recommended |
| **SDM630** (3-phase, multi-register) | **Yes** — designed for this | Best for 3-phase/multi-circuit |

### ADS1115 sampling limitations (documented)

- 860 SPS max in single-shot; ~240 SPS in continuous mode.
- 4 channels share **one** ADC via mux → voltage and current samples are
  NOT simultaneous → phase error → wrong PF on non-linear loads.
- 16-bit resolution is adequate, but isolation (isolated ADC front-end
  like AMC1311 or per-channel isolation) is mandatory near mains.

**Conclusion**: ADS1115 is acceptable for *experimentally* estimating
power on a single circuit where PF≈1 (resistive loads), but it cannot
replace a true-energy meter for billing-grade per-circuit kWh. The
project therefore keeps the meter-per-circuit architecture and treats
ADS1115 as an optional low-cost *apparent-power estimator* only.

## Recommended expansion path (no new hardware claimed)

1. **Firmware**: extend `DeviceConfig`/`TelemetryReading` with
   `circuit_id`; SDM120 driver already parameterized by Modbus address —
   instantiate N drivers on separate UARTs or a Modbus multiplexer.
2. **Backend**: `device_id` already keys every table — multi-device
   works today; ML pipeline processes per-device series.
3. **Dashboard**: device selector already filters by `device_id`.
4. **If ADS1115 is used anyway**: add `ads1115_manager` module sampling
   V+I at ≥1 kSa/s equivalent bursts, label outputs
   `apparent_power_est_va` — **never** write to `real_power_w`.

Status: **DESIGN COMPLETE / HARDWARE BLOCKED** — no ADS1115 or second
meter is available on this machine.
