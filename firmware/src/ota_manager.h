#ifndef OTA_MANAGER_H
#define OTA_MANAGER_H

#include <Arduino.h>

// ============================================================================
// OTA update manager (ArduinoOTA).
//
// Authentication: HTTP basic-style username/password set via ArduinoOTA
// setCredentials(). This is password authentication ONLY - it is NOT a
// cryptographically signed firmware image. Do not treat OTA as secure
// against a motivated attacker on the LAN; use a trusted network segment
// or add signing before production use.
// ============================================================================

class OtaManager {
public:
  void begin();
  void loop();   // ArduinoOTA handles asynchronously; loop kept for symmetry
};

#endif // OTA_MANAGER_H
