"""Manual clock for tests that inspect combinational strobes before a tick."""
from cocotb.triggers import Timer


async def edge(d):
    await Timer(10, unit="ns")
    d.clk.value = 1
    await Timer(10, unit="ns")
    d.clk.value = 0
