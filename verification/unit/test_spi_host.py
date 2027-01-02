import cocotb
from rtl_clock import edge


@cocotb.test()
async def burst_boundary_partial_word_and_reads(d):
    d.clk.value = d.rst_n.value = d.sclk.value = d.mosi.value = 0
    d.cs_n.value = 1
    d.read_data.value = 0x53abcdef
    await edge(d)
    d.rst_n.value = 1
    writes = []

    async def send(header, bits):
        d.cs_n.value = 0
        result = 0
        for bit in f"{header:016b}" + bits:
            d.mosi.value = int(bit)
            d.sclk.value = 0
            await edge(d)
            result = (result << 1) | int(d.miso.value)
            d.sclk.value = 1
            await edge(d)
            if int(d.write_valid.value):
                writes.append((int(d.write_addr.value), int(d.write_data.value)))
        d.cs_n.value = 1
        d.sclk.value = 0
        await edge(d)
        return result

    await send(0x02fe, "1"*32 + "0"*64)
    await send(0x0200, "1"*31)
    assert writes == [(254, 0xffffffff), (255, 0)]
    assert await send(0x8200, "0"*64) == 0x53abcdef53abcdef
