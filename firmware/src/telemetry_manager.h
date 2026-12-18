#ifndef TELEMETRY_MANAGER_H
#define TELEMETRY_MANAGER_H

#include <Arduino.h>
#include <stddef.h>

#include "energy_meter.h"

// ============================================================================
// Telemetry payload builder.
// Produces the versioned JSON contract published on home/energy/v1/main.
// Only valid measured values are emitted; missing fields are omitted rather
// than fabricated. See docs/TELEMETRY_SCHEMA.md for the full contract.
// ============================================================================

class TelemetryManager {
public:
  // Build the telemetry JSON into `buf` (caller-provided, >=512 bytes).
  // Returns payload length, or 0 on failure.
  size_t buildTelemetryPayload(char* buf, size_t bufSize,
                               const EnergyReading& reading,
                               bool wifiConnected, const char* driverName);

  // Build a device status JSON payload.
  size_t buildStatusPayload(char* buf, size_t bufSize,
                            bool wifiConnected, bool mqttConnected,
                            uint32_t consecutiveErrors,
                            const char* driverName,
                            const char* meterError);

private:
  void _appendIsoTimestamp(String& json);
};

#endif // TELEMETRY_MANAGER_H
