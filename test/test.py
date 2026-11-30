# SPDX-FileCopyrightText: © 2026 Leo Wang
# SPDX-License-Identifier: Apache-2.0

from collections import deque
import os
import random

import cocotb
from cocotb.triggers import Timer

from sim.matmul_model import matmul_model
from sim.vpu_model import vpu_model

S_VALID, S_READY, S_LAST = 0x01, 0x02, 0x04
M_VALID, M_READY, M_LAST = 0x10, 0x20, 0x40
LOAD_WEIGHTS, LOAD_ACTIVATIONS, MATMUL = 0x20, 0x40, 0x60
FP8, RELU = 0x08, 0x01
WEIGHTS = [0x42, 0xB8, 0x38, 0x40]
ACTIVATIONS = [0x38, 0x40, 0xBC, 0x41]


def result_packet(activations, weights, mode):
    rows = [activations[:2], activations[2:]]
    weight_rows = [weights[:2], weights[2:]]
    result = bytearray()
    for row in matmul_model(rows, weight_rows):
        for word in row:
            fp32, fp8 = vpu_model(word, bool(mode & RELU))
            if mode & FP8:
                result.append(fp8)
            else:
                result.extend(fp32.to_bytes(4, "little"))
    return bytes(result)


class StreamBench:
    """Drive the host pins and check every output beat, even while sending input."""

    def __init__(self, dut, rng=None):
        self.dut = dut
        self.rng = rng
        self.expected = deque()
        self.held = None
        self.context = "stream"

    async def reset(self):
        self.dut.ena.value = 1
        self.dut.clk.value = 0
        self.dut.rst_n.value = 0
        self.expected.clear()
        self.held = None
        # Allow reset to propagate through the gate-level netlist.
        flags = await self.cycle(ready=False)
        assert not flags & M_VALID
        self.dut.rst_n.value = 1
        flags = await self.cycle(ready=False)
        assert flags == S_READY, "TPU must be idle after reset"

    def expect(self, packet):
        for index, byte in enumerate(packet):
            beat = (byte, index == len(packet) - 1)
            self.expected.append((beat, self.context, index))

    async def cycle(self, control=0, data=0, ready=None):
        if ready is None:
            ready = self.rng is None or bool(self.rng.getrandbits(1))
        self.dut.uio_in.value = control | (M_READY if ready else 0)
        self.dut.ui_in.value = data
        # Sample settled pins immediately before the transfer edge.
        await Timer(100, unit="ns")
        flags = int(self.dut.uio_out.value)
        assert int(self.dut.uio_oe.value) == S_READY | M_VALID | M_LAST
        if self.held is not None:
            assert flags & M_VALID, f"{self.context}: valid dropped under backpressure"
        if flags & M_VALID:
            beat = (int(self.dut.uo_out.value), bool(flags & M_LAST))
            assert self.expected, f"{self.context}: unexpected output {beat}"
            expected, context, index = self.expected[0]
            assert beat == expected, f"{context}, byte {index}: got {beat}, expected {expected}"
            if self.held is not None:
                assert beat == self.held, f"{self.context}: data or TLAST changed during stall"
            self.held = None if ready else beat
            if ready:
                self.expected.popleft()

        self.dut.clk.value = 1
        await Timer(100, unit="ns")
        self.dut.clk.value = 0
        return flags

    async def send(self, byte, last=False):
        if self.rng is not None:
            for _ in range(self.rng.randrange(4)):
                # Data and TLAST are don't-care while input valid is low.
                await self.cycle(control=S_LAST, data=self.rng.randrange(256))
        for _ in range(256):
            flags = await self.cycle(S_VALID | (S_LAST if last else 0), byte)
            if flags & S_READY:
                return
        raise AssertionError(f"{self.context}: timed out sending 0x{byte:02x}")

    async def load(self, command, data, last=True):
        await self.send(command)
        for index, byte in enumerate(data):
            await self.send(byte, last and index == len(data) - 1)

    async def drain(self):
        for _ in range(256):
            if not self.expected:
                flags = await self.cycle(ready=True)
                assert flags == S_READY, f"{self.context}: expected idle after packet"
                return
            await self.cycle()
        raise AssertionError(f"{self.context}: missing {len(self.expected)} result bytes")

    async def stall_at(self, remaining):
        """Accept up to the selected beat, then hold it for eight clock edges."""
        for _ in range(64):
            await self.cycle(ready=len(self.expected) > remaining)
            if self.held is not None:
                break
        assert len(self.expected) == remaining and self.held is not None, self.context
        for _ in range(8):
            await self.cycle(ready=False)


@cocotb.test()
async def test_matrix_multiply(dut):
    """Directed signed multiply, little-endian FP32, and ReLU replay."""
    bus = StreamBench(dut)
    await bus.reset()
    bus.context = "directed FP32 multiply"
    await bus.load(LOAD_WEIGHTS, WEIGHTS)
    await bus.load(LOAD_ACTIVATIONS, ACTIVATIONS)
    # [[4.5, 3.0], [-1.5, 6.0]], independently encoded as little-endian FP32.
    bus.expect(bytes.fromhex("00009040 00004040 0000c0bf 0000c040"))
    # Backpressure at each FP32 byte position, plus the packet's final byte.
    for remaining in (16, 15, 14, 13, 1):
        await bus.stall_at(remaining)
        await bus.cycle(ready=True)
    await bus.drain()
    bus.context = "directed FP8 ReLU replay"
    await bus.send(MATMUL | FP8 | RELU)
    bus.expect(bytes.fromhex("49 44 00 4c"))
    await bus.drain()

    bus.context = "FP32 low-byte serialization"
    weights = [0x6E, 0x24, 0x01, 0x55]
    activations = [0x65, 0x07, 0x50, 0x91]
    await bus.load(LOAD_WEIGHTS, weights)
    await bus.load(LOAD_ACTIVATIONS, activations)
    bus.expect(result_packet(activations, weights, 0))
    await bus.drain()


@cocotb.test()
async def test_randomized_stream(dut):
    """Overlap command presentation with output stalls and check accepted bytes in order."""
    seed = int(os.getenv("TPU_TEST_SEED", "0x545055"), 0)
    dut._log.info("TPU_TEST_SEED=%#x", seed)
    rng = random.Random(seed)
    bus = StreamBench(dut, rng)
    await bus.reset()
    finite = [x for x in range(256) if x & 0x7F != 0x7F]
    modes = [0, RELU, FP8, FP8 | RELU]
    for case in range(64):
        bus.context = f"seed={seed:#x}, matrix={case}"
        activations = rng.choices(finite, k=4)
        weights = rng.choices(finite, k=4)
        await bus.load(LOAD_WEIGHTS, weights)
        # Rotate the first mode so both command paths exercise every format/op.
        for replay in range(4):
            mode = modes[(case + replay) % 4]
            bus.context = f"seed={seed:#x}, matrix={case}, replay={replay}, mode={mode:#x}"
            if replay == 0:
                await bus.load(LOAD_ACTIVATIONS | mode, activations)
            else:
                await bus.send(MATMUL | mode)
            bus.expect(result_packet(activations, weights, mode))
            # Present the next command while busy. send() holds it until ready.
    await bus.drain()


@cocotb.test()
async def test_packet_boundaries(dut):
    """Exercise early TLAST on each payload length and implicit end at four bytes."""
    bus = StreamBench(dut)
    await bus.reset()
    weights = WEIGHTS.copy()
    activations = ACTIVATIONS.copy()
    await bus.load(LOAD_WEIGHTS, weights)
    await bus.load(LOAD_ACTIVATIONS, activations)
    bus.expect(result_packet(activations, weights, 0))
    await bus.drain()
    for length in range(1, 5):
        bus.context = f"payload length {length}"
        # A short load updates the buffer prefix. Other entries retain their values.
        weights[:length] = [0x38 + length] * length
        activations[:length] = [0xBB + length] * length
        await bus.load(LOAD_WEIGHTS, weights[:length], last=length < 4)
        await bus.load(LOAD_ACTIVATIONS, activations[:length], last=length < 4)
        bus.expect(result_packet(activations, weights, 0))
        await bus.drain()


@cocotb.test()
async def test_reset_in_flight(dut):
    """Abort partial loads, computation, and stalled output including the final byte."""
    bus = StreamBench(dut)
    await bus.reset()
    for phase in ("weights", "activations", "compute", "mid-output", "fp32-last", "fp8-last"):
        bus.context = f"reset during {phase}"
        if phase == "weights":
            await bus.send(LOAD_WEIGHTS)
            await bus.send(0x7E)
        else:
            await bus.load(LOAD_WEIGHTS, WEIGHTS)
            if phase == "activations":
                await bus.send(LOAD_ACTIVATIONS)
                await bus.send(0xFE)
            else:
                mode = FP8 if phase == "fp8-last" else 0
                await bus.load(LOAD_ACTIVATIONS | mode, ACTIVATIONS)
                bus.expect(result_packet(ACTIVATIONS, WEIGHTS, mode))
                if phase == "compute":
                    await bus.cycle(ready=False)
                else:
                    remaining = 14 if phase == "mid-output" else 1
                    await bus.stall_at(remaining)
        await bus.reset()
        await bus.send(MATMUL)
        bus.expect(bytes(16))
        await bus.drain()
        # Check a fresh nonzero transaction after each recovery.
        await bus.load(LOAD_WEIGHTS, WEIGHTS)
        await bus.load(LOAD_ACTIVATIONS, ACTIVATIONS)
        bus.expect(result_packet(ACTIVATIONS, WEIGHTS, 0))
        await bus.drain()


@cocotb.test()
async def test_reset_clears_each_operand_buffer(dut):
    bus = StreamBench(dut)
    await bus.reset()
    # With both operands nonzero before reset, reload just one operand at a time.
    # Replaying immediately after reset alone would hide a stale operand times zero.
    for reload_weights in (True, False):
        await bus.load(LOAD_WEIGHTS, WEIGHTS)
        await bus.load(LOAD_ACTIVATIONS, ACTIVATIONS)
        bus.expect(result_packet(ACTIVATIONS, WEIGHTS, 0))
        await bus.drain()
        await bus.reset()
        if reload_weights:
            await bus.load(LOAD_WEIGHTS, WEIGHTS)
            await bus.send(MATMUL)
        else:
            await bus.load(LOAD_ACTIVATIONS, ACTIVATIONS)
        bus.expect(bytes(16))
        await bus.drain()
