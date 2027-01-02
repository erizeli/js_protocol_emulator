"""Exercise only Tiny Tapeout's external ports so the same test works after routing."""

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, ReadOnly, RisingEdge


START, STOP, READY = 0x04, 0x08, 0x10
VALID, ACTIVE, OVERFLOW = 0x10, 0x20, 0x40


@cocotb.test()
async def capture_through_pins(dut):
    dut.ena.value = 0
    dut.rst_n.value = 0
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    cocotb.start_soon(Clock(dut.clk, 20, unit="ns").start())

    async def cycle(inputs, selected=1, reset=False):
        await FallingEdge(dut.clk)
        dut.ena.value = selected
        dut.rst_n.value = int(not reset)
        dut.ui_in.value = inputs
        await RisingEdge(dut.clk)
        await ReadOnly()
        assert int(dut.uio_oe.value) == (0x7F if selected else 0)
        return int(dut.uo_out.value), int(dut.uio_out.value)

    assert await cycle(0, selected=0, reset=True) == (0, 0)
    assert await cycle(START | 1) == (0, ACTIVE)
    await cycle(1)
    await cycle(1)
    # Both sample pins change on cycle 3. Hold the event until ready.
    first = (3, ACTIVE | VALID | (3 << 2) | 2)
    assert await cycle(2) == first
    assert await cycle(2) == first
    # The receiver takes the first event as pin 0 rises.
    second = VALID | (1 << 2) | 3
    assert await cycle(READY | 3) == (2, ACTIVE | second)
    assert await cycle(STOP | 3) == (2, second)
    _, status = await cycle(READY | 3)
    assert status & (VALID | ACTIVE | OVERFLOW) == 0

    # With ready low, a second change must stop capture and keep the first.
    await cycle(START)
    await cycle(1)
    assert await cycle(0) == (1, OVERFLOW | VALID | (1 << 2) | 1)
    assert await cycle(0, reset=True) == (0, 0)
