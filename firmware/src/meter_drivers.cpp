#include <stddef.h>
#include <string.h>

#include "meter_drivers.h"
#include "modbus_manager.h"
#include "config.h"

// ============================================================================
// SDM120 driver - register map per Eastron "SDM120 Modbus Protocol
// Implementation V2.4". All parameters are 32-bit IEEE-754 floats in input
// registers (FC04), ABCD word order.
// ============================================================================

static bool readF(ModbusManager& mb, uint16_t addr, float& v) {
  // FC04 path: readInputRegistersFloat32 equivalent via readFloat32 is FC03.
  // SDM120 measurements live in INPUT registers, so we decode manually.
  uint16_t regs[2];
  if (!mb.readInputRegisters(addr, 2, regs, 2)) return false;
  uint32_t raw = ((uint32_t)regs[0] << 16) | (uint32_t)regs[1];
  memcpy(&v, &raw, sizeof(float));
  return true;
}

bool Sdm120Driver::readSample(EnergyReading& out, ModbusManager& mb) {
  out.valid = false;
  memset(&out.voltage, 0, sizeof(out) - offsetof(EnergyReading, voltage));

  // Independent reads: a failure on one parameter must not fabricate it.
  float v = 0, i = 0, p = 0, s = 0, pf = 0, f = 0, e = 0;

  out.voltage_valid         = readF(mb, 0x0000, v);
  out.current_valid         = readF(mb, 0x0006, i);
  out.real_power_valid      = readF(mb, 0x000C, p);
  out.apparent_power_valid  = readF(mb, 0x0012, s);
  out.power_factor_valid    = readF(mb, 0x001E, pf);
  out.frequency_valid       = readF(mb, 0x0046, f);
  out.energy_valid          = readF(mb, 0x0048, e);  // import active energy, kWh

  if (out.voltage_valid)         out.voltage = v;
  if (out.current_valid)         out.current = i;
  if (out.real_power_valid)      out.real_power = p;
  if (out.apparent_power_valid)  out.apparent_power = s;
  if (out.power_factor_valid)    out.power_factor = pf;
  if (out.frequency_valid)       out.frequency = f;
  if (out.energy_valid)          out.energy_kwh = e;

  return out.voltage_valid || out.current_valid || out.real_power_valid;
}

// ============================================================================
// PZEM-004T v3 driver - UNVERIFIED register map (see header warning).
// Uses FC03 holding registers; energy register decoded as uint32 Wh.
// ============================================================================

bool Pzem004TV3Driver::readSample(EnergyReading& out, ModbusManager& mb) {
  out.valid = false;
  memset(&out.voltage, 0, sizeof(out) - offsetof(EnergyReading, voltage));

  float v = 0, i = 0, p = 0, s = 0, pf = 0, f = 0;
  uint32_t eWh = 0;

  out.voltage_valid         = mb.readFloat32(0x0000, v, 0);
  out.current_valid         = mb.readFloat32(0x0002, i, 0);
  out.real_power_valid      = mb.readFloat32(0x0004, p, 0);
  out.apparent_power_valid  = mb.readFloat32(0x0006, s, 0);
  out.power_factor_valid    = mb.readFloat32(0x000A, pf, 0);
  out.frequency_valid       = mb.readFloat32(0x000C, f, 0);
  // Energy: 32-bit Wh at 0x0012. Low-word-first is common on PZEM units.
  out.energy_valid          = mb.readUInt32(0x0012, eWh, 1);

  if (out.voltage_valid)         out.voltage = v;
  if (out.current_valid)         out.current = i;
  if (out.real_power_valid)      out.real_power = p;
  if (out.apparent_power_valid)  out.apparent_power = s;
  if (out.power_factor_valid)    out.power_factor = pf;
  if (out.frequency_valid)       out.frequency = f;
  if (out.energy_valid)          out.energy_kwh = (float)eWh / 1000.0f;

  return out.voltage_valid || out.current_valid || out.real_power_valid;
}

// ============================================================================

IMeterDriver* createMeterDriver() {
#if METER_TYPE == METER_PZEM004T_V3
  static Pzem004TV3Driver driver;
  return &driver;
#else
  static Sdm120Driver driver;
  return &driver;
#endif
}
