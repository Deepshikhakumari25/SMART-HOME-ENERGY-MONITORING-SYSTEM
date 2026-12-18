#include "modbus_manager.h"
#include "config.h"

#include <ModbusMaster.h>

// ESP32 Arduino core has no SoftwareSerial; UART2 (Serial2) is used with
// remappable RX/TX pins, which suits the RS-485 transceiver wiring.
static HardwareSerial modbusSerial(2);
static ModbusMaster modbus;

ModbusManager::ModbusManager()
  : _ready(false), _slaveAddress(1), _lastErrorCode(0) {
  _lastError[0] = '\0';
}

bool ModbusManager::begin(int rxPin, int txPin, unsigned long baud, uint8_t slaveAddress) {
  _slaveAddress = slaveAddress;

  modbusSerial.begin(baud, SERIAL_8N1, rxPin, txPin);
  // ModbusMaster 2.x API: slave id first, then the stream.
  modbus.begin(slaveAddress, modbusSerial);
  // Response timeout is the library constant ku16MBResponseTimeout (2000 ms);
  // ModbusMaster 2.x exposes no runtime setter.

  _ready = true;
  return true;
}

bool ModbusManager::readHoldingRegisters(uint16_t startAddress, uint16_t quantity,
                                         uint16_t* dest, uint16_t maxDest) {
  if (!_ready || dest == nullptr || quantity == 0 || quantity > maxDest) {
    snprintf(_lastError, sizeof(_lastError), "bad args");
    return false;
  }

  uint8_t result = modbus.readHoldingRegisters(startAddress, quantity);
  _lastErrorCode = result;
  if (result != modbus.ku8MBSuccess) {
    snprintf(_lastError, sizeof(_lastError), "modbus rc=%u", result);
    return false;
  }

  for (uint16_t i = 0; i < quantity; i++) {
    dest[i] = modbus.getResponseBuffer(i);
  }
  return true;
}

bool ModbusManager::readInputRegisters(uint16_t startAddress, uint16_t quantity,
                                       uint16_t* dest, uint16_t maxDest) {
  if (!_ready || dest == nullptr || quantity == 0 || quantity > maxDest) {
    snprintf(_lastError, sizeof(_lastError), "bad args");
    return false;
  }

  uint8_t result = modbus.readInputRegisters(startAddress, quantity);
  _lastErrorCode = result;
  if (result != modbus.ku8MBSuccess) {
    snprintf(_lastError, sizeof(_lastError), "modbus rc=%u", result);
    return false;
  }

  for (uint16_t i = 0; i < quantity; i++) {
    dest[i] = modbus.getResponseBuffer(i);
  }
  return true;
}

bool ModbusManager::readFloat32(uint16_t startAddress, float& value, int wordOrder) {
  uint16_t regs[2];
  if (!readHoldingRegisters(startAddress, 2, regs, 2)) {
    return false;
  }

  // Modbus registers arrive most-significant-word first for Eastron/SDM
  // meters. wordOrder==1 requests swapped (low word first) for meters that
  // use CDAB layout.
  uint16_t w[2] = { regs[0], regs[1] };
  if (wordOrder == 1) {
    w[0] = regs[1];
    w[1] = regs[0];
  }

  uint32_t raw = ((uint32_t)w[0] << 16) | (uint32_t)w[1];
  memcpy(&value, &raw, sizeof(float));
  return true;
}

bool ModbusManager::readUInt32(uint16_t startAddress, uint32_t& value, int wordOrder) {
  uint16_t regs[2];
  if (!readHoldingRegisters(startAddress, 2, regs, 2)) {
    return false;
  }
  uint16_t w0 = (wordOrder == 1) ? regs[1] : regs[0];
  uint16_t w1 = (wordOrder == 1) ? regs[0] : regs[1];
  value = ((uint32_t)w0 << 16) | (uint32_t)w1;
  return true;
}

const char* ModbusManager::lastError() const {
  return _lastError;
}
