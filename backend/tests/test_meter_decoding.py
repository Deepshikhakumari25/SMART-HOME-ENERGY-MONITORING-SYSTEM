"""Energy meter register decoding tests (mocked Modbus responses).

IMPORTANT: this tests a Python MIRROR of the firmware decoding algorithm
(32-bit IEEE-754 float across two Modbus registers, ABCD word order) to
validate the byte-level logic. It does NOT execute the ESP32 firmware -
firmware compile/hardware verification is a separate, pending step.
"""

import struct

import pytest


def regs_for_float(value: float) -> list[int]:
    """Encode a float as two Modbus registers, ABCD (high word first)."""
    raw = struct.unpack(">I", struct.pack(">f", value))[0]
    return [(raw >> 16) & 0xFFFF, raw & 0xFFFF]


def decode_float32(regs: list[int], word_order: int = 0) -> float:
    """Mirror of ModbusManager::readFloat32 / SDM120 readF()."""
    w = [regs[0], regs[1]]
    if word_order == 1:
        w = [regs[1], regs[0]]
    raw = (w[0] << 16) | w[1]
    return struct.unpack(">f", struct.pack(">I", raw))[0]


class FakeModbus:
    """Mocked ModbusManager returning scripted register values."""

    def __init__(self, register_map: dict[int, list[int]]):
        self._map = register_map
        self.calls = []

    def readInputRegisters(self, addr, qty, dest, max_dest):
        self.calls.append(("FC04", addr, qty))
        if addr not in self._map:
            return False
        regs = self._map[addr]
        dest[:qty] = regs[:qty]
        return True

    def readHoldingRegisters(self, addr, qty, dest, max_dest):
        self.calls.append(("FC03", addr, qty))
        if addr not in self._map:
            return False
        regs = self._map[addr]
        dest[:qty] = regs[:qty]
        return True


def test_sdm120_voltage_decoding():
    regs = regs_for_float(230.4)
    mb = FakeModbus({0x0000: regs})
    dest = [0, 0]
    assert mb.readInputRegisters(0x0000, 2, dest, 2)
    assert decode_float32(dest) == pytest.approx(230.4, abs=0.01)


def test_sdm120_full_map_decoding():
    """Decode a full set of SDM120 input registers (FC04 offsets)."""
    sdm120_map = {
        0x0000: regs_for_float(230.4),   # voltage
        0x0006: regs_for_float(4.35),    # current
        0x000C: regs_for_float(977.5),   # active power W
        0x0012: regs_for_float(1002.24), # apparent power VA
        0x001E: regs_for_float(0.975),   # power factor
        0x0046: regs_for_float(50.0),    # frequency
        0x0048: regs_for_float(12.45),   # import energy kWh
    }
    mb = FakeModbus(sdm120_map)
    out = {}
    for addr, name in [(0x0000, "voltage"), (0x0006, "current"),
                       (0x000C, "real_power"), (0x0012, "apparent_power"),
                       (0x001E, "power_factor"), (0x0046, "frequency"),
                       (0x0048, "energy_kwh")]:
        dest = [0, 0]
        assert mb.readInputRegisters(addr, 2, dest, 2), f"read failed at {addr:#x}"
        out[name] = decode_float32(dest)

    assert out["voltage"] == pytest.approx(230.4, abs=0.01)
    assert out["real_power"] == pytest.approx(977.5, abs=0.01)
    assert out["energy_kwh"] == pytest.approx(12.45, abs=0.001)
    # All reads must use FC04 (input registers) for SDM120 measurements.
    assert all(fc == "FC04" for fc, _, _ in mb.calls)


def test_word_order_swap_detectable():
    """Swapped word order produces a wrong value -> catches byte-order bugs."""
    regs = regs_for_float(230.4)
    correct = decode_float32(regs, word_order=0)
    wrong = decode_float32(regs, word_order=1)
    assert correct == pytest.approx(230.4, abs=0.01)
    assert wrong != pytest.approx(230.4, abs=1.0)


def test_comm_failure_returns_false():
    mb = FakeModbus({})
    dest = [0, 0]
    assert not mb.readInputRegisters(0x0000, 2, dest, 2)
