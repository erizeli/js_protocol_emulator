import cocotb
from rtl_clock import edge


@cocotb.test()
async def all_addresses_and_disabled_hold(d):
    d.clk.value = 0
    d.en.value = d.write_en.value = 1
    for i in range(256):
        d.addr.value = i
        d.write_data.value = i * 0x01010101
        await edge(d)
    d.write_en.value = 0
    for i in reversed(range(256)):
        d.addr.value = i
        await edge(d)
        assert int(d.read_data.value) == i * 0x01010101
    d.en.value = 0
    d.addr.value = 42
    await edge(d)
    assert int(d.read_data.value) == 0
