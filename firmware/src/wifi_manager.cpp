#include "wifi_manager.h"
#include "config.h"

#include <WiFi.h>
#include <time.h>

WifiManager::WifiManager()
  : _connecting(false), _connectStartMs(0), _lastAttemptMs(0),
    _timeSynced(false), _timeSyncRequested(false) {
  _ssid[0] = '\0';
  _password[0] = '\0';
}

void WifiManager::begin(const char* ssid, const char* password) {
  strncpy(_ssid, ssid, sizeof(_ssid) - 1);
  strncpy(_password, password, sizeof(_password) - 1);
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(false);  // we manage reconnects ourselves
  _startConnect();
}

void WifiManager::_startConnect() {
  Serial.printf("[wifi] connecting to %s ...\n", _ssid);
  WiFi.begin(_ssid, _password);
  _connecting = true;
  _connectStartMs = millis();
  _lastAttemptMs = millis();
}

void WifiManager::loop() {
  if (isConnected()) {
    if (_timeSyncRequested && !_timeSynced) {
      syncTime();
    }
    return;
  }

  unsigned long now = millis();

  // If a connect attempt has been running longer than the timeout, reset it.
  if (_connecting && (now - _connectStartMs) > WIFI_CONNECT_TIMEOUT_MS) {
    Serial.println("[wifi] connect timeout, retrying");
    WiFi.disconnect();
    _connecting = false;
  }

  // Periodic reconnect attempts.
  if (!_connecting && (now - _lastAttemptMs) >= WIFI_RECONNECT_INTERVAL_MS) {
    _startConnect();
  }
}

bool WifiManager::isConnected() const {
  return WiFi.status() == WL_CONNECTED;
}

const char* WifiManager::ipAddress() const {
  // Cache the String - returning c_str() of a temporary would dangle.
  _ipCache = WiFi.localIP().toString();
  return _ipCache.c_str();
}

const char* WifiManager::ssid() const {
  _ssidCache = WiFi.SSID();
  return _ssidCache.c_str();
}

void WifiManager::syncTime() {
  if (!isConnected() || _timeSynced) return;
  _timeSyncRequested = true;

  configTime(0, 0, NTP_SERVER_1, NTP_SERVER_2);

  // Wait briefly for the first valid time (bounded so loop() stays live).
  time_t now = time(nullptr);
  for (int i = 0; i < 20 && now < 1600000000; i++) {
    delay(250);
    now = time(nullptr);
  }
  if (now >= 1600000000) {
    _timeSynced = true;
    Serial.println("[wifi] NTP time synced");
  }
}
