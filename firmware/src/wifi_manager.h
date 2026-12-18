#ifndef WIFI_MANAGER_H
#define WIFI_MANAGER_H

#include <Arduino.h>

// ============================================================================
// Wi-Fi connection manager.
// - Non-blocking connect with timeout
// - Automatic reconnect with fixed interval
// - Status query for telemetry/status reporting
// ============================================================================

class WifiManager {
public:
  WifiManager();

  // Kick off connection. Returns immediately; check isConnected() later.
  void begin(const char* ssid, const char* password);

  // Call every loop iteration. Handles reconnect attempts.
  void loop();

  bool isConnected() const;
  const char* ipAddress() const;
  const char* ssid() const;

  // Start NTP sync once Wi-Fi is up (call from loop; no-op until connected).
  void syncTime();
  bool timeSynced() const { return _timeSynced; }

private:
  void _startConnect();

  char _ssid[64];
  char _password[64];
  mutable String _ipCache;
  mutable String _ssidCache;
  bool _connecting;
  unsigned long _connectStartMs;
  unsigned long _lastAttemptMs;
  bool _timeSynced;
  bool _timeSyncRequested;
};

#endif // WIFI_MANAGER_H
