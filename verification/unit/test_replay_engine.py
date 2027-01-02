import random
import cocotb
from cocotb.triggers import Timer
from rtl_clock import edge


@cocotb.test()
async def masked_replay_and_invalid_delta(d):
    rng = random.Random(59)
    d.clk.value = d.rst_n.value = d.start.value = 0
    d.stop.value = d.assertion_halt.value = 0
    d.baseline.value = 5
    d.drive_mask.value = 0x7f
    d.hold_last.value = 0
    await edge(d)
    d.rst_n.value = 1
    for entries in [[(1, 0, 0), (1, 2, 2), (2, 1, 0)],
                    [(rng.randint(1, 5), rng.randrange(256), rng.randrange(256))
                     for _ in range(256)], [(0, 1, 1)]]:
        d.length.value = len(entries)
        d.start.value = 1

        async def step():
            await Timer(1, unit="ns")
            read = int(d.read_en.value)
            address = int(d.read_addr.value)
            await edge(d)
            if read:
                delta, mask, value = entries[address]
                d.read_data.value = delta << 16 | mask << 8 | value

        await step()
        d.start.value = 0
        await step()
        current = 5
        for delta, mask, value in entries:
            for _ in range(delta):
                assert int(d.outputs.value) == current
                assert int(d.enables.value) == 0x7f
                await step()
            if delta:
                current = (current & ~mask) | (value & mask)
                assert int(d.outputs.value) == current
        await step()
        assert int(d.halted.value) and not int(d.enables.value)
        assert int(d.invalid.value) == (entries[-1][0] == 0)


@cocotb.test()
async def stop_suppresses_executing_and_keeps_finishing(d):
    d.clk.value = d.rst_n.value = d.start.value = 0
    d.stop.value = d.assertion_halt.value = 0
    d.baseline.value = 5
    d.drive_mask.value = 0x7f
    d.hold_last.value = 0
    d.length.value = 1
    d.read_data.value = (4 << 16) | (1 << 8) | 1
    await edge(d)
    d.rst_n.value = 1
    d.start.value = 1
    await edge(d)
    d.start.value = 0
    await edge(d)
    assert int(d.executing.value) == 1
    d.stop.value = 1
    await Timer(1, unit="ns")
    assert int(d.executing.value) == 0
    assert int(d.finishing.value) == 1
    await edge(d)
    d.stop.value = 0
    assert int(d.halted.value) == 1 and int(d.enables.value) == 0
    assert int(d.outputs.value) == 5
