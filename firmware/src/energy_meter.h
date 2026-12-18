#ifndef ENERGY_METER_H
#define ENERGY_METER_H

#include <Arduino.h>
#include <stdint.h>

#include "modbus_manager.h"

// ============================================================================
// Energy meter abstraction layer.
//
// IMeterDriver isolates the register-level protocol of each supported meter.
// All drivers MUST provide real measured values only - never fabricated data.
//
// Supported drivers:
//   - Sdm120Driver       : Eastron SDM120 Modbus RTU (primary, single phase)
//   - Pzem004TV3Driver   : PZEM-004T v3 (Modbus RTU variant, unverified map)
//
// NOTE: register maps are implemented from published documentation.
// They MUST be verified against the physical meter manual/datasheet and a
// real device before being trusted for billing or safety decisions.
// ============================================================================

struct EnergyReading {
  bool     valid;             // true only if all required fields decoded
  bool     voltage_valid;
  bool     current_valid;
  bool     real_power_valid;
  bool     apparent_power_valid;
  bool     power_factor_valid;
  bool     frequency_valid;
  bool     energy_valid;

  float    voltage;           // V
  float    current;           // A
  float    real_power;        // W  (active power)
  float    apparent_power;    // VA (apparent power - NOT real power)
  float    power_factor;      // dimensionless, signed per meter convention
  float    frequency;         // Hz
  float    energy_kwh;        // kWh cumulative imported energy

  uint32_t error_count;       // consecutive communication/validation errors
  uint32_t uptime_ms;
};

class ModbusManager;

class IMeterDriver {
public:
  virtual ~IMeterDriver() {}
  // Populate `out` with one measurement sample via the supplied Modbus
  // interface. Returns true on success. Implementations must never invent
  // values - on any failure they must return false and leave `out` untouched.
  virtual bool readSample(EnergyReading& out, ModbusManager& mb) = 0;
  virtual const char* name() const = 0;
};

class EnergyMeter {
public:
  EnergyMeter();

  // Configure UART + driver. Call once in setup().
  bool begin(int rxPin, int txPin, unsigned long baud, uint8_t modbusAddress,
             IMeterDriver* driver);

  // Poll the meter if the read interval has elapsed. Non-blocking.
  void loop();

  // Access the internal Modbus manager (used by meter drivers).
  ModbusManager& modbus() { return _modbus; }

  // Latest validated reading (invalid readings are NOT stored).
  const EnergyReading& latest() const { return _latest; }
  bool hasValidReading() const { return _latest.valid; }
  uint32_t consecutiveErrors() const { return _consecutiveErrors; }

private:
  bool _readOnce();

  ModbusManager _modbus;
  IMeterDriver* _driver;
  EnergyReading _latest;
  EnergyReading _candidate;
  unsigned long _lastReadMs;
  unsigned long _readIntervalMs;
  uint32_t _consecutiveErrors;
  bool _ready;
};

#endif // ENERGY_METER_H
