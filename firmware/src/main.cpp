// ============================================================================
// Smart Home Energy Monitoring System - ESP32 firmware entry point
//
// Flow per loop iteration:
//   1. Wi-Fi maintenance (connect/reconnect/NTP)
//   2. OTA handling
//   3. MQTT connect/loop
//   4. Meter polling (non-blocking, interval-driven)
//   5. Telemetry publish (only when a valid sample exists)
//   6. Periodic status publish
// ============================================================================

#include <Arduino.h>

#include "config.h"
#include "wifi_manager.h"
#include "mqtt_manager.h"
#include "energy_meter.h"
#include "meter_drivers.h"
#include "telemetry_manager.h"
#include "ota_manager.h"
#include "modbus_manager.h"

static WifiManager      wifiMgr;
static MqttManager      mqttMgr;
static EnergyMeter      meter;
static TelemetryManager telemetry;
static OtaManager       ota;
static IMeterDriver*    meterDriver;

static unsigned long lastStatusPublishMs = 0;
static const unsigned long STATUS_INTERVAL_MS = 30000;

void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.println();
  Serial.println("=== Smart Home Energy Monitor ===");
  Serial.printf("device_id=%s fw=%s meter=%s\n",
                DEVICE_ID, FIRMWARE_VERSION,
#if METER_TYPE == METER_PZEM004T_V3
                "pzem004t_v3");
#else
                "sdm120");
#endif

  meterDriver = createMeterDriver();

  wifiMgr.begin(WIFI_SSID, WIFI_PASSWORD);

  bool meterOk = meter.begin(METER_UART_RX_PIN, METER_UART_TX_PIN,
                             METER_UART_BAUD, METER_MODBUS_ADDRESS,
                             meterDriver);
  if (!meterOk) {
    Serial.println("[setup] meter init failed - node will report degraded status");
  }

  mqttMgr.begin(MQTT_BROKER, MQTT_PORT, MQTT_USERNAME, MQTT_PASSWORD,
                DEVICE_ID);
  ota.begin();
}

void loop() {
  wifiMgr.loop();
  wifiMgr.syncTime();          // no-op until connected
  ota.loop();
  mqttMgr.loop();
  meter.loop();

  bool wifiUp = wifiMgr.isConnected();
  bool mqttUp = mqttMgr.isConnected();

  // Publish telemetry only when we hold a valid measured sample.
  const EnergyReading& reading = meter.latest();
  if (mqttUp && meter.hasValidReading()) {
    static char payload[640];
    size_t len = telemetry.buildTelemetryPayload(
        payload, sizeof(payload), reading, wifiUp, meterDriver->name());
    if (len > 0) {
      if (!mqttMgr.publishTelemetry(payload)) {
        Serial.println("[mqtt] telemetry publish failed");
      }
    }
  } else if (mqttUp && !meter.hasValidReading()) {
    // Never publish fabricated zeros - send a degraded status instead.
    static char payload[384];
    size_t len = telemetry.buildStatusPayload(
        payload, sizeof(payload), wifiUp, mqttUp,
        meter.consecutiveErrors(), meterDriver->name(),
        meter.consecutiveErrors() > 0 ? "no valid meter sample" : "");
    if (len > 0) mqttMgr.publishTelemetry(payload);
  }

  // Periodic retained device status.
  unsigned long now = millis();
  if (mqttUp && (now - lastStatusPublishMs) >= STATUS_INTERVAL_MS) {
    lastStatusPublishMs = now;
    static char status[448];
    size_t len = telemetry.buildStatusPayload(
        status, sizeof(status), wifiUp, mqttUp,
        meter.consecutiveErrors(), meterDriver->name(),
        meter.consecutiveErrors() > 10 ? "meter comms failing" : "");
    if (len > 0) mqttMgr.publishStatus(status);
  }
}
