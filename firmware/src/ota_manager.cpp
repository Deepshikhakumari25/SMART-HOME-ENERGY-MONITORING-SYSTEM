#include "ota_manager.h"
#include "config.h"

#include <ArduinoOTA.h>

void OtaManager::begin() {
  ArduinoOTA.setHostname(OTA_HOSTNAME);

  // Password auth only - NOT signed firmware. See header comment.
  if (strlen(OTA_PASSWORD) > 0) {
    ArduinoOTA.setPassword(OTA_PASSWORD);
  }
  if (strlen(OTA_USERNAME) > 0) {
    ArduinoOTA.setUsername(OTA_USERNAME);
  }

  ArduinoOTA.onStart([]() {
    Serial.println("[ota] update start");
  });
  ArduinoOTA.onEnd([]() {
    Serial.println("[ota] update end");
  });
  ArduinoOTA.onProgress([](unsigned int progress, unsigned int total) {
    Serial.printf("[ota] %u%%\r", (progress * 100) / total);
  });
  ArduinoOTA.onError([](ota_error_t error) {
    Serial.printf("[ota] error %u\n", error);
  });

  ArduinoOTA.begin();
  Serial.printf("[ota] ready - host %s\n", OTA_HOSTNAME);
}

void OtaManager::loop() {
  ArduinoOTA.handle();
}
