#include "telemetry_manager.h"
#include "config.h"

#include <ArduinoJson.h>
#include <time.h>

void TelemetryManager::_appendIsoTimestamp(String& json) {
  time_t now = time(nullptr);
  if (now < 1600000000) {
    // NTP not yet synced - report uptime instead of a fake timestamp.
    json += ",\"time_source\":\"uptime\"";
    return;
  }
  struct tm tmv;
  gmtime_r(&now, &tmv);
  char ts[25];
  strftime(ts, sizeof(ts), "%Y-%m-%dT%H:%M:%SZ", &tmv);
  json += ",\"timestamp\":\"";
  json += ts;
  json += "\",\"time_source\":\"ntp\"";
}

size_t TelemetryManager::buildTelemetryPayload(char* buf, size_t bufSize,
                                               const EnergyReading& reading,
                                               bool wifiConnected,
                                               const char* driverName) {
  if (buf == nullptr || bufSize < 128) return 0;

  JsonDocument doc;
  doc["schema_version"] = "1.0";
  doc["device_id"] = DEVICE_ID;
  doc["device_name"] = DEVICE_NAME;
  doc["firmware_version"] = FIRMWARE_VERSION;
  doc["meter_driver"] = driverName;
  doc["wifi"] = wifiConnected;
  doc["uptime_ms"] = reading.uptime_ms;

  // Only emit fields that were actually measured and validated.
  if (reading.voltage_valid)         doc["voltage"] = reading.voltage;
  if (reading.current_valid)         doc["current"] = reading.current;
  if (reading.real_power_valid)      doc["real_power"] = reading.real_power;
  if (reading.apparent_power_valid)  doc["apparent_power"] = reading.apparent_power;
  if (reading.power_factor_valid)    doc["power_factor"] = reading.power_factor;
  if (reading.frequency_valid)       doc["frequency"] = reading.frequency;
  if (reading.energy_valid)          doc["energy_kwh"] = reading.energy_kwh;

  if (reading.valid) {
    doc["measurement_status"] = "ok";
  } else {
    doc["measurement_status"] = "degraded";
    doc["consecutive_errors"] = reading.error_count;
  }

  // Timestamp handling: ISO-8601 UTC when NTP synced, else uptime marker.
  time_t now = time(nullptr);
  if (now >= 1600000000) {
    struct tm tmv;
    gmtime_r(&now, &tmv);
    char ts[25];
    strftime(ts, sizeof(ts), "%Y-%m-%dT%H:%M:%SZ", &tmv);
    doc["timestamp"] = ts;
    doc["time_source"] = "ntp";
  } else {
    doc["time_source"] = "uptime";
  }

  size_t len = serializeJson(doc, buf, bufSize);
  if (len == 0 || len >= bufSize) return 0;
  buf[len] = '\0';
  return len;
}

size_t TelemetryManager::buildStatusPayload(char* buf, size_t bufSize,
                                            bool wifiConnected,
                                            bool mqttConnected,
                                            uint32_t consecutiveErrors,
                                            const char* driverName,
                                            const char* meterError) {
  if (buf == nullptr || bufSize < 128) return 0;

  JsonDocument doc;
  doc["schema_version"] = "1.0";
  doc["device_id"] = DEVICE_ID;
  doc["device_name"] = DEVICE_NAME;
  doc["firmware_version"] = FIRMWARE_VERSION;
  doc["meter_driver"] = driverName;
  doc["status"] = (wifiConnected && mqttConnected) ? "online" : "degraded";
  doc["wifi"] = wifiConnected;
  doc["mqtt"] = mqttConnected;
  doc["meter_errors"] = consecutiveErrors;
  if (meterError != nullptr && meterError[0] != '\0') {
    doc["meter_error"] = meterError;
  }

  time_t now = time(nullptr);
  if (now >= 1600000000) {
    struct tm tmv;
    gmtime_r(&now, &tmv);
    char ts[25];
    strftime(ts, sizeof(ts), "%Y-%m-%dT%H:%M:%SZ", &tmv);
    doc["timestamp"] = ts;
    doc["time_source"] = "ntp";
  } else {
    doc["time_source"] = "uptime";
  }

  size_t len = serializeJson(doc, buf, bufSize);
  if (len == 0 || len >= bufSize) return 0;
  buf[len] = '\0';
  return len;
}
