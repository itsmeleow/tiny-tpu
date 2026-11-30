"""Check activation and downcasting on both sides of every normal FP8 bin."""

from struct import pack

import cocotb
from cocotb.triggers import Timer

from sim.fp8_model import fp8_to_float32
from sim.vpu_model import vpu_model


@cocotb.test()
async def test_vpu_boundaries(dut):
    magnitudes = {0, 1, 0x007FFFFF, 0x00800000, 0x7F7FFFFF, 0x7F800000, 0x7FC00000}
    for fp8 in range(0x08, 0x7F):
        boundary = int.from_bytes(pack(">f", fp8_to_float32(fp8)), "big")
        magnitudes.update((boundary - 1, boundary, boundary + 1))
    for magnitude in sorted(magnitudes):
        for sign in (0, 0x80000000):
            word = sign | magnitude
            for relu in (False, True):
                dut.fp32_in.value = word
                dut.vpu_op.value = int(relu)
                await Timer(1, unit="ns")
                actual = (int(dut.fp32_out.value), int(dut.fp8_out.value))
                expected = vpu_model(word, relu)
                assert actual == expected, (f"in={word:08x}, relu={relu}", actual, expected)
