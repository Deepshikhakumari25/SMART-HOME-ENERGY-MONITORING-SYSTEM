// ============================================================================
// VIRTUAL MODBUS RTU SLAVE - simulated SDM120 register responses for Wokwi.
//
// What this is:  a minimal hand-rolled Modbus RTU slave (slave address 1,
//                2400 baud 8N1, UART2 GPIO16/17) that answers FC04 reads on
//                the SAME input-register offsets used by the real firmware
//                driver firmware/src/meter_drivers.cpp (Sdm120Driver).
//
// What this is NOT: a real SDM120, a verified register map, or any kind of
//                physical measurement. Values are a plausible simulated
//                household load curve. Physical validation remains pending.
//
// Supported:    FC04 (read input registers) only.
// Unsupported:  FC03 and all write/coils/discrete inputs -> Modbus
//                exception response 0x01 (illegal function), matching what
//                a real meter would do for unsupported functions.
//
// Register map emulated (0-based input-register offsets, float32 ABCD):
//   0x0000 Voltage        0x0006 Current        0x000C Active Power (W)
//   0x0012 Apparent Power 0x001E Power Factor   0x0046 Frequency (Hz)
//   0x0048 Import Energy (kWh, cumulative)
// ============================================================================

#include <Arduino.h>
#include <stdint.h>
#include <string.h>

static HardwareSerial mbSerial(2);   // UART2, GPIO16 RX / GPIO17 TX

static const uint8_t  SLAVE_ADDR        = 1;
static const uint16_t FC_READ_HOLDING   = 0x03;
static const uint16_t FC_READ_INPUT     = 0x04;
static const uint32_t MB_BAUD           = 2400;
static const unsigned long FRAME_GAP_MS = 30;   // >3.5 char times @2400

// --- simulated values -------------------------------------------------------
// Plausible single-phase household profile: slow daily-ish swing plus small
// faster noise. Energy accumulates at a believable ~0.4 kWh/h average.

static float simulatedVoltage(float t) {
  return 230.0f + 1.5f * sinf(t / 600.0f);
}

static float simulatedCurrent(float t) {
  float a = 0.9f
          + 0.6f * sinf(t / 240.0f)
          + 0.3f * sinf(t / 97.0f)
          + 0.15f * sinf(t / 31.0f);
  return a < 0.05f ? 0.05f : a;
}

static float simulatedRealPower(float t) {
  return simulatedVoltage(t) * simulatedCurrent(t) * 0.96f;  // W
}

static float simulatedApparentPower(float t) {
  return simulatedVoltage(t) * simulatedCurrent(t);          // VA
}

static float simulatedEnergy(float t) {
  // cumulative kWh - monotonic, ~0.42 kWh/h average drift
  return 120.0f + (t / 3600.0f) * 0.42f;
}

// base address -> simulated float32 measurement
static float registerFloat(uint16_t base, float t) {
  switch (base) {
    case 0x0000: return simulatedVoltage(t);
    case 0x0006: return simulatedCurrent(t);
    case 0x000C: return simulatedRealPower(t);
    case 0x0012: return simulatedApparentPower(t);
    case 0x001E: return 0.96f;
    case 0x0046: return 50.0f + 0.15f * sinf(t / 120.0f);
    case 0x0048: return simulatedEnergy(t);
    default:     return 0.0f;
  }
}

static const uint16_t REG_BASES[] = {
  0x0000, 0x0006, 0x000C, 0x0012, 0x001E, 0x0046, 0x0048
};

// Return the 16-bit register at `addr` (ABCD float word order).
static uint16_t registerWord(uint16_t addr, float t) {
  for (size_t i = 0; i < sizeof(REG_BASES) / sizeof(REG_BASES[0]); i++) {
    uint16_t base = REG_BASES[i];
    if (addr == base || addr == base + 1) {
      uint32_t bits;
      float v = registerFloat(base, t);
      memcpy(&bits, &v, sizeof(bits));
      return (addr == base) ? (uint16_t)(bits >> 16)
                            : (uint16_t)(bits & 0xFFFF);
    }
  }
  return 0;
}

// --- Modbus RTU primitives ---------------------------------------------------

static uint16_t crc16Modbus(const uint8_t* data, size_t len) {
  uint16_t crc = 0xFFFF;
  for (size_t i = 0; i < len; i++) {
    crc ^= data[i];
    for (int b = 0; b < 8; b++) {
      crc = (crc & 0x0001) ? (uint16_t)((crc >> 1) ^ 0xA001) : (uint16_t)(crc >> 1);
    }
  }
  return crc;
}

static void sendException(uint8_t fc, uint8_t code) {
  uint8_t resp[5];
  resp[0] = SLAVE_ADDR;
  resp[1] = (uint8_t)(fc | 0x80);
  resp[2] = code;
  uint16_t crc = crc16Modbus(resp, 3);
  resp[3] = (uint8_t)(crc & 0xFF);
  resp[4] = (uint8_t)(crc >> 8);
  mbSerial.write(resp, sizeof(resp));
  mbSerial.flush();
}

static void handleRequest(const uint8_t* req, size_t len) {
  if (len < 8 || req[0] != SLAVE_ADDR) return;

  uint8_t  fc    = req[1];
  uint16_t start = ((uint16_t)req[2] << 8) | req[3];
  uint16_t qty   = ((uint16_t)req[4] << 8) | req[5];
  uint16_t crcRx = (uint16_t)req[6] | ((uint16_t)req[7] << 8);

  if (crc16Modbus(req, 6) != crcRx) {
    Serial.println("[meter-sim] bad CRC - frame dropped");
    return;
  }

  if (fc != FC_READ_INPUT) {
    // Only FC04 is emulated. FC03/others get a proper Modbus exception.
    sendException(fc, 0x01);
    return;
  }
  if (qty == 0 || qty > 125) {
    sendException(fc, 0x03);   // illegal data value
    return;
  }

  float t = millis() / 1000.0f;
  uint8_t resp[3 + 250 + 2];
  resp[0] = SLAVE_ADDR;
  resp[1] = FC_READ_INPUT;
  resp[2] = (uint8_t)(qty * 2);
  for (uint16_t i = 0; i < qty; i++) {
    uint16_t w = registerWord((uint16_t)(start + i), t);
    resp[3 + i * 2]     = (uint8_t)(w >> 8);
    resp[3 + i * 2 + 1] = (uint8_t)(w & 0xFF);
  }
  size_t dataLen = 3 + qty * 2;
  uint16_t crc = crc16Modbus(resp, dataLen);
  resp[dataLen]     = (uint8_t)(crc & 0xFF);
  resp[dataLen + 1] = (uint8_t)(crc >> 8);
  mbSerial.write(resp, dataLen + 2);
  mbSerial.flush();
}

// --- frame assembly ----------------------------------------------------------

static uint8_t  rxBuf[256];
static size_t   rxLen = 0;
static unsigned long lastRxMs = 0;

void setup() {
  Serial.begin(115200);
  mbSerial.begin(MB_BAUD, SERIAL_8N1, 16, 17);   // RX=16, TX=17 (mirrors node)
  Serial.println("[meter-sim] virtual SDM120 Modbus slave @ addr 1, 2400 8N1");
  Serial.println("[meter-sim] SIMULATED DATA ONLY - not a physical meter");
}

void loop() {
  while (mbSerial.available()) {
    uint8_t b = (uint8_t)mbSerial.read();
    if (rxLen == 0 || (millis() - lastRxMs) < FRAME_GAP_MS) {
      if (rxLen < sizeof(rxBuf)) rxBuf[rxLen++] = b;
    } else {
      rxLen = 0;
      rxBuf[rxLen++] = b;
    }
    lastRxMs = millis();
  }

  if (rxLen >= 8 && (millis() - lastRxMs) >= FRAME_GAP_MS) {
    handleRequest(rxBuf, rxLen);
    rxLen = 0;
  }
}
