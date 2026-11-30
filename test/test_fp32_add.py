"""Bit-exact checks for the TPU's normal-or-zero, truncating accumulator."""

import random

import cocotb
from cocotb.triggers import Timer

from sim.pe_model import fp32_add_model


@cocotb.test()
async def test_alignment_and_normalization(dut):
    rng = random.Random(0xADD)
    pairs = [
        (a, b)
        for a in (0, 0x80000000, 0x00800000, 0x7F7FFFFF, 0xFF7FFFFF)
        for b in (0, 0x80000000, 0x80800001, 0x7F7FFFFF, 0xFF7FFFFF)
    ]
    # Match and nearly cancel across every possible leading-zero position.
    one = 0x3F800000
    pairs.append((one, one | 0x80000000))
    for bit in range(23):
        pairs.append((one + (1 << bit), one | 0x80000000))
    # Cross the shifter cutoff (23, 24, 25) with all operand sign combinations.
    for gap in [*range(26), 63, 127, 253]:
        for big_sign in (0, 1):
            for small_sign in (0, 1):
                big = (big_sign << 31) | (254 << 23) | rng.getrandbits(23)
                small = (small_sign << 31) | ((254 - gap) << 23) | rng.getrandbits(23)
                pairs.append((big, small))

    def normal():
        return (rng.getrandbits(1) << 31) | (rng.randrange(1, 255) << 23) | rng.getrandbits(23)

    pairs.extend((normal(), normal()) for _ in range(2048))
    for a, b in pairs:
        expected = fp32_add_model(a, b)
        for left, right in ((a, b), (b, a)):
            dut.a.value = left
            dut.b.value = right
            await Timer(1, unit="ns")
            actual = int(dut.res.value)
            assert actual == expected, f"{left:08x} + {right:08x}: {actual:08x} != {expected:08x}"
