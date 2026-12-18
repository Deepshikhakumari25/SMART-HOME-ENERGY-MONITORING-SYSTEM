#ifndef MQTT_MANAGER_H
#define MQTT_MANAGER_H

#include <Arduino.h>
#include <stddef.h>

class PubSubClient;
class WiFiClient;

// ============================================================================
// MQTT manager (PubSubClient over plain TCP - suitable for a trusted LAN).
// - Broker connection with username/password auth
// - Automatic reconnect with interval
// - Last Will and Testament on the status topic (offline marker)
// - Versioned topics from config.h
// ============================================================================

class MqttManager {
public:
  MqttManager();
  ~MqttManager();

  bool begin(const char* broker, uint16_t port, const char* username,
             const char* password, const char* clientId);

  void loop();
  bool isConnected() const;

  bool publishTelemetry(const char* payload);
  bool publishStatus(const char* payload);

  // LWT payload published by the broker if we disconnect ungracefully.
  static const char* lwtPayload();

private:
  bool _connect();

  char _broker[128];
  uint16_t _port;
  char _username[64];
  char _password[64];
  char _clientId[64];
  unsigned long _lastAttemptMs;
  bool _ready;

  WiFiClient* _netClient;
  PubSubClient* _client;
};

#endif // MQTT_MANAGER_H
