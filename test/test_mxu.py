import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, FallingEdge, ReadOnly


# Test random matrix multiply pairs
async def test_mxu(dut):
    Clock(dut.clk, 100, unit="ns").start(start_high=False)
    # reset array
    await FallingEdge(dut.clk)
    dut.rst_n.value = 0

    # load weights
    weights = [[1,2], [3, 4]]
    act_row0 = [1,2]
    act_row1 = [3,4]
    await RisingEdge(dut.clk)