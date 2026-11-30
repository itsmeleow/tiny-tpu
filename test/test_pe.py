import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, ReadOnly, RisingEdge

from sim.pe_model import pe_model


@cocotb.test()
async def test_pe(dut):
    dut.rst_n.value = 0
    dut.weight_load.value = 0
    dut.step_en.value = 0
    dut.in_valid.value = 0
    dut.activation_in.value = 0
    dut.psum_in.value = 0
    Clock(dut.clk, 100, unit="ns").start(start_high=False)
    await FallingEdge(dut.clk)

    dut.rst_n.value = 1
    dut.weight_load.value = 1
    dut.weight_in.value = 0x40  # 2
    await FallingEdge(dut.clk)

    dut.weight_load.value = 0
    dut.step_en.value = 1
    dut.in_valid.value = 1
    dut.activation_in.value = 0x44  # 3
    await RisingEdge(dut.clk)
    await ReadOnly()
    assert dut.activation_out_valid.value == 1
    assert dut.activation_out.value == 0x44
    assert dut.out_valid.value == 0

    # Hold the multiply stage while the array is stalled.
    await FallingEdge(dut.clk)
    dut.step_en.value = 0
    dut.in_valid.value = 0
    dut.activation_in.value = 0
    await FallingEdge(dut.clk)

    dut.step_en.value = 1
    dut.psum_in.value = 0x3F800000  # 1 arrives from the row above
    await RisingEdge(dut.clk)
    await ReadOnly()
    assert dut.out_valid.value == 1
    assert dut.psum_out.value == 0x40E00000  # 1 + 2 * 3 = 7
    assert dut.activation_out_valid.value == 0


@cocotb.test()
async def test_pipeline_stalls_and_bubbles(dut):
    rng = random.Random(0x5045)
    finite = [i for i in range(256) if i & 0x7F != 0x7F]
    dut.rst_n.value = 0
    dut.step_en.value = 0
    dut.weight_load.value = 0
    dut.in_valid.value = 0
    Clock(dut.clk, 100, unit="ns").start(start_high=False)
    await FallingEdge(dut.clk)
    dut.rst_n.value = 1

    weight = 0
    pending = None  # Activation and weight accepted by the multiply stage.
    result = None
    covered = set()
    for cycle in range(512):
        step = rng.getrandbits(1)
        valid = rng.getrandbits(1)
        load = rng.getrandbits(1)
        activation = rng.choice(finite)
        next_weight = rng.choice(finite)
        psum = (rng.getrandbits(1) << 31) | (rng.randrange(1, 255) << 23) | rng.getrandbits(23)
        dut.step_en.value = step
        dut.in_valid.value = valid
        dut.weight_load.value = load
        dut.activation_in.value = activation
        dut.weight_in.value = next_weight
        dut.psum_in.value = psum
        covered.add((step, valid, load, pending is not None))
        if step:
            result = pe_model(*pending, psum) if pending is not None else None
            pending = (activation, weight) if valid else None
        if load:
            weight = next_weight
        await RisingEdge(dut.clk)
        await ReadOnly()
        assert int(dut.activation_out_valid.value) == (pending is not None), cycle
        assert int(dut.out_valid.value) == (result is not None), cycle
        if pending is not None:
            assert int(dut.activation_out.value) == pending[0], cycle
        if result is not None:
            assert int(dut.psum_out.value) == result, cycle
        await FallingEdge(dut.clk)
    assert len(covered) == 16, "Missing step / input valid / weight load / pending product combination"
