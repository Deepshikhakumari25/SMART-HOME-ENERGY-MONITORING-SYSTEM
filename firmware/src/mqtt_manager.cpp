#include "mqtt_manager.h"
#include "config.h"

#include <WiFi.h>
#include <PubSubClient.h>

MqttManager::MqttManager()
  : _port(1883), _lastAttemptMs(0), _ready(false),
    _netClient(nullptr), _client(nullptr) {
  _broker[0] = '\0'; _username[0] = '\0';
  _password[0] = '\0'; _clientId[0] = '\0';
}

MqttManager::~MqttManager() {
  delete _client;
  delete _netClient;
}

bool MqttManager::begin(const char* broker, uint16_t port,
                        const char* username, const char* password,
                        const char* clientId) {
  strncpy(_broker, broker, sizeof(_broker) - 1);
  _port = port;
  strncpy(_username, username, sizeof(_username) - 1);
  strncpy(_password, password, sizeof(_password) - 1);
  strncpy(_clientId, clientId, sizeof(_clientId) - 1);

  _netClient = new WiFiClient();
  _client = new PubSubClient(*_netClient);
  _client->setServer(_broker, _port);
  _client->setBufferSize(1024);
  _client->setKeepAlive(30);

  _ready = true;
  return true;
}

bool MqttManager::_connect() {
  // Last Will: broker publishes this if we drop ungracefully.
  const char* willPayload = lwtPayload();
  bool ok;
  if (strlen(_username) > 0) {
    ok = _client->connect(_clientId, _username, _password,
                          MQTT_TOPIC_LWT, 1, true, willPayload);
  } else {
    ok = _client->connect(_clientId, MQTT_TOPIC_LWT, 1, true, willPayload);
  }
  if (ok) {
    Serial.printf("[mqtt] connected to %s:%u as %s\n", _broker, _port, _clientId);
  } else {
    Serial.printf("[mqtt] connect failed rc=%d\n", _client->state());
  }
  return ok;
}

void MqttManager::loop() {
  if (!_ready) return;
  unsigned long now = millis();

  if (_client->connected()) {
    _client->loop();
    return;
  }
  if ((now - _lastAttemptMs) >= MQTT_RECONNECT_INTERVAL_MS) {
    _lastAttemptMs = now;
    _connect();
  }
}

bool MqttManager::isConnected() const {
  return _client != nullptr && _client->connected();
}

bool MqttManager::publishTelemetry(const char* payload) {
  if (!isConnected()) return false;
  return _client->publish(MQTT_TOPIC_TELEMETRY, payload, false);
}

bool MqttManager::publishStatus(const char* payload) {
  if (!isConnected()) return false;
  return _client->publish(MQTT_TOPIC_STATUS, payload, true);  // retained
}

const char* MqttManager::lwtPayload() {
  return "{\"device_id\":\"" DEVICE_ID "\",\"status\":\"offline\","
         "\"firmware_version\":\"" FIRMWARE_VERSION "\"}";
}
