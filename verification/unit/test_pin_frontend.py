import cocotb
from rtl_clock import edge


@cocotb.test()
async def two_stages(d):
    d.rst_n.value = d.clk.value = d.async_pins.value = 0
    await edge(d)
    d.rst_n.value = 1
    last = 0x8000
    for value in [0xffff, 0, 0x55aa, 1, 0]:
        d.async_pins.value = value
        await edge(d)
        assert int(d.pins.value) == last
        last = value
