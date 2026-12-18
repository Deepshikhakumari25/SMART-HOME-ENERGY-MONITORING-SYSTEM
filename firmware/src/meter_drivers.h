#ifndef METER_DRIVERS_H
#define METER_DRIVERS_H

#include "energy_meter.h"

// ============================================================================
// Concrete meter drivers.
//
// Register maps below are transcribed from manufacturer/published protocol
// documentation. They MUST be verified against the physical device before
// use in production. Any mismatch shows up as implausible values, which the
// EnergyMeter plausibility checks will reject - but verify anyway.
// ============================================================================

// ---------------------------------------------------------------------------
// Eastron SDM120-Modbus (Modbus Protocol Implementation V2.4)
// Single-phase DIN-rail meter, Modbus RTU over RS-485.
//
// All measurements are read via FC04 (input registers, 0-based offsets):
//   0x0000 Voltage L-N      float32  Volts
//   0x0006 Current          float32  Amps
//   0x000C Active Power     float32  Watts   -> real_power
//   0x0012 Apparent Power   float32  VA      -> apparent_power
//   0x001E Power Factor     float32  -
//   0x0046 Frequency        float32  Hz
//   0x0048 Import Energy    float32  kWh     -> energy_kwh (cumulative)
//   0x0156 Total Energy     float32  kWh     (import+export per meter config)
//
// Byte/word order: floats are IEEE-754, most-significant word first (ABCD).
// Factory defaults: slave address 1, 2400 baud 8N1 - check the meter label.
// ---------------------------------------------------------------------------
class Sdm120Driver : public IMeterDriver {
public:
  bool readSample(EnergyReading& out, ModbusManager& mb) override;
  const char* name() const override { return "sdm120"; }
};

// ---------------------------------------------------------------------------
// PZEM-004T v3 (Modbus RTU variant)
// Single-phase energy meter module.
//
// WARNING: the PZEM-004T v3 register map varies between firmware clones.
// This map follows the commonly published v3 Modbus layout and is marked
// UNVERIFIED - validate against your specific unit's documentation before
// trusting readings. Reads use FC03 (holding registers):
//   0x0000 Voltage          float32  Volts
//   0x0002 Current          float32  Amps
//   0x0004 Active Power     float32  Watts
//   0x0006 Apparent Power   float32  VA
//   0x000A Power Factor     float32  -
//   0x000C Frequency        float32  Hz
//   0x0012 Energy           uint32   Wh -> converted to kWh
// Word order on many PZEM units is low-word-first for energy; floats are
// typically ABCD. VERIFY per unit.
// ---------------------------------------------------------------------------
class Pzem004TV3Driver : public IMeterDriver {
public:
  bool readSample(EnergyReading& out, ModbusManager& mb) override;
  const char* name() const override { return "pzem004t_v3"; }
};

// Factory helper: returns the driver matching METER_TYPE in config.h.
IMeterDriver* createMeterDriver();

#endif // METER_DRIVERS_H
