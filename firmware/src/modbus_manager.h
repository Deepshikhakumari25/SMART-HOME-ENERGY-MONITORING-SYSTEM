#ifndef MODBUS_MANAGER_H
#define MODBUS_MANAGER_H

#include <Arduino.h>
#include <stdint.h>

// ============================================================================
// Modbus RTU manager.
//
// Thin wrapper over the ModbusMaster library that centralises:
//   - UART configuration for the RS-485 transceiver
//   - slave address handling
//   - transaction timeout
//   - 32-bit float decoding with configurable byte/word order
//
// The ModbusMaster library performs CRC generation/verification; this class
// exposes transaction-level errors so callers can react without retry loops.
// ============================================================================

class ModbusManager {
public:
  ModbusManager();

  // Initialise SoftwareSerial/HardwareSerial on rx/tx pins at the given baud.
  bool begin(int rxPin, int txPin, unsigned long baud, uint8_t slaveAddress);

  bool isReady() const { return _ready; }
  uint8_t slaveAddress() const { return _slaveAddress; }

  // Read `quantity` holding registers starting at `startAddress` into `dest`.
  // Returns true on a successful Modbus transaction (CRC + slave response ok).
  bool readHoldingRegisters(uint16_t startAddress, uint16_t quantity,
                            uint16_t* dest, uint16_t maxDest);

  // Read input registers (function 0x04). Same semantics as above.
  bool readInputRegisters(uint16_t startAddress, uint16_t quantity,
                          uint16_t* dest, uint16_t maxDest);

  // Convenience: read a 32-bit IEEE-754 float spanning two holding registers.
  // `wordOrder`: 0 = high word first (ABCD, Eastron/SDM default),
  //              1 = low word first (CDAB, some meters).
  // Byte order within the 32-bit value is always big-endian per Modbus spec.
  bool readFloat32(uint16_t startAddress, float& value, int wordOrder = 0);

  // Convenience: read an unsigned 32-bit integer spanning two registers.
  bool readUInt32(uint16_t startAddress, uint32_t& value, int wordOrder = 0);

  // Last transaction error string (from ModbusMaster getResponseBuffer / rc).
  const char* lastError() const;

private:
  bool _ready;
  uint8_t _slaveAddress;
  uint16_t _lastErrorCode;
  char _lastError[48];
};

#endif // MODBUS_MANAGER_H
