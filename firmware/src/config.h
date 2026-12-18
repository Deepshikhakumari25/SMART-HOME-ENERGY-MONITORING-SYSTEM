#ifndef CONFIG_H
#define CONFIG_H

// ============================================================================
// Smart Home Energy Monitoring System - firmware configuration
// All secrets come from secrets.h (git-ignored). Copy secrets.h.example.
// Build-time overrides are also supported via -D flags in platformio.ini.
// ============================================================================

#include <Arduino.h>

// Optional secrets header (never committed to version control).
// WOKWI_SIM builds (see [env:wokwi] in platformio.ini) deliberately skip
// secrets.h so real credentials can never leak into the simulation build -
// all values then come from -D build flags.
#if __has_include("secrets.h") && !defined(WOKWI_SIM)
  #include "secrets.h"
#endif

#ifndef WIFI_SSID
  #define WIFI_SSID "CHANGE_ME"
#endif
#ifndef WIFI_PASSWORD
  #define WIFI_PASSWORD "CHANGE_ME"
#endif

#ifndef MQTT_BROKER
  #define MQTT_BROKER "192.168.1.10"
#endif
#ifndef MQTT_PORT
  #define MQTT_PORT 1883
#endif
#ifndef MQTT_USERNAME
  #define MQTT_USERNAME ""
#endif
#ifndef MQTT_PASSWORD
  #define MQTT_PASSWORD ""
#endif

#ifndef DEVICE_ID
  #define DEVICE_ID "energy-node-001"
#endif
#ifndef DEVICE_NAME
  #define DEVICE_NAME "Main Energy Monitor"
#endif
#ifndef FIRMWARE_VERSION
  #define FIRMWARE_VERSION "1.0.0"
#endif

#ifndef OTA_HOSTNAME
  #define OTA_HOSTNAME DEVICE_ID
#endif
#ifndef OTA_USERNAME
  #define OTA_USERNAME ""
#endif
#ifndef OTA_PASSWORD
  #define OTA_PASSWORD "CHANGE_ME_OTA_PASSWORD"
#endif

// --- Modbus / meter selection ---
// METER_TYPE: METER_SDM120 or METER_PZEM004T_V3
#ifndef METER_TYPE
  #define METER_TYPE METER_SDM120
#endif

#define METER_SDM120       0
#define METER_PZEM004T_V3  1

// Hardware pins (ESP32 DevKit default UART2)
#ifndef METER_UART_RX_PIN
  #define METER_UART_RX_PIN 16
#endif
#ifndef METER_UART_TX_PIN
  #define METER_UART_TX_PIN 17
#endif
// SDM120 factory default is 2400 baud 8N1 - MUST match the meter label.
// PZEM-004T v3 commonly runs at 9600 baud.
#ifndef METER_UART_BAUD
  #define METER_UART_BAUD 2400
#endif

// Slave address on the RS-485 bus (SDM120 factory default = 1)
#ifndef METER_MODBUS_ADDRESS
  #define METER_MODBUS_ADDRESS 1
#endif

// Polling / timing
#ifndef METER_READ_INTERVAL_MS
  #define METER_READ_INTERVAL_MS 2000
#endif
#ifndef WIFI_CONNECT_TIMEOUT_MS
  #define WIFI_CONNECT_TIMEOUT_MS 15000
#endif
#ifndef WIFI_RECONNECT_INTERVAL_MS
  #define WIFI_RECONNECT_INTERVAL_MS 10000
#endif
#ifndef MQTT_RECONNECT_INTERVAL_MS
  #define MQTT_RECONNECT_INTERVAL_MS 5000
#endif
#ifndef NTP_SERVER_1
  #define NTP_SERVER_1 "pool.ntp.org"
#endif
#ifndef NTP_SERVER_2
  #define NTP_SERVER_2 "time.nist.gov"
#endif

// Topic structure (versioned)
#define MQTT_TOPIC_TELEMETRY "home/energy/v1/main"
#define MQTT_TOPIC_STATUS    "home/energy/v1/node1/status"
#define MQTT_TOPIC_LWT       MQTT_TOPIC_STATUS

#endif // CONFIG_H
