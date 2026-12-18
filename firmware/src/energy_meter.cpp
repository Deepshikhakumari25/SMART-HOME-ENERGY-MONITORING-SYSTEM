#include "energy_meter.h"
#include "config.h"

EnergyMeter::EnergyMeter()
  : _driver(nullptr), _lastReadMs(0), _readIntervalMs(METER_READ_INTERVAL_MS),
    _consecutiveErrors(0), _ready(false) {
  memset(&_latest, 0, sizeof(_latest));
  memset(&_candidate, 0, sizeof(_candidate));
}

bool EnergyMeter::begin(int rxPin, int txPin, unsigned long baud,
                        uint8_t modbusAddress, IMeterDriver* driver) {
  if (driver == nullptr) {
    Serial.println("[meter] no driver configured");
    return false;
  }
  _driver = driver;
  _modbus.begin(rxPin, txPin, baud, modbusAddress);
  _ready = _modbus.isReady();
  if (!_ready) {
    Serial.println("[meter] modbus init failed");
  }
  return _ready;
}

void EnergyMeter::loop() {
  if (!_ready) return;
  unsigned long now = millis();
  if ((unsigned long)(now - _lastReadMs) >= _readIntervalMs) {
    _lastReadMs = now;
    _readOnce();
  }
}

bool EnergyMeter::_readOnce() {
  _candidate = EnergyReading{};
  _candidate.uptime_ms = millis();
  _candidate.valid = false;

  bool ok = _driver->readSample(_candidate, _modbus);

  // Sanity validation: a decoded sample must contain plausible values.
  // We never publish fabricated zeros - invalid samples keep the previous
  // valid reading (or stay invalid if none has ever succeeded).
  if (ok) {
    const EnergyReading& r = _candidate;
    bool plausible = true;
    if (r.voltage_valid && (r.voltage < 80.0f || r.voltage > 300.0f)) plausible = false;
    if (r.current_valid && (r.current < -100.0f || r.current > 200.0f)) plausible = false;
    if (r.frequency_valid && (r.frequency < 40.0f || r.frequency > 70.0f)) plausible = false;
    if (r.power_factor_valid && (r.power_factor < -1.5f || r.power_factor > 1.5f)) plausible = false;
    if (r.energy_valid && r.energy_kwh < 0.0f) plausible = false;

    if (plausible && (r.voltage_valid || r.current_valid || r.real_power_valid)) {
      _candidate.valid = true;
      _latest = _candidate;
      _consecutiveErrors = 0;
      return true;
    }
  }

  _consecutiveErrors++;
  _candidate = _latest;  // retain last known-good sample metadata
  _candidate.valid = false;
  return false;
}
