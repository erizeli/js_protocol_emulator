import random
import cocotb
from cocotb.triggers import Timer, ClockCycles, FallingEdge
from cocotb.clock import Clock
from model.trace import TraceCapture
from model.assertions import Failure
from model.host import readback
from rtl_clock import edge


@cocotb.test()
async def randomized_history_and_freeze(d):
    rng = random.Random(312)
    channels = [12, 10, 1, 0, 2, 6, 7, 5]
    d.clk.value = 0
    d.channels.value = sum(pin << (4*i) for i, pin in enumerate(channels))
    d.rst_n.value = 1
    d.tick.value = 1
    for limit, timeout, cause in [(0, 20, 311), (25, 12, 320), (256, 500, 301),
                                   (4, 50, 0), (10, 30, None)]:
        d.post_limit.value = limit
        d.timeout_cycles.value = timeout
        d.start.value = 1
        await edge(d)
        d.start.value = 0
        ref = TraceCapture(channels, post_events=limit, timeout=timeout)
        memory = [0]*256
        for t in range(600):
            pins = rng.randrange(8192)
            d.pins.value = pins
            d.timestamp.value = t
            d.trigger.value = t == cause
            d.freeze.value = t == 330
            failure = Failure(t, 1, "timeout") if t == cause else None
            ref.step(pins, failure=failure, freeze=t == 330)
            await Timer(1, unit="ns")
            written = ref.last_cycle == t and t > 0
            assert int(d.write_en.value) == written, t
            if written:
                word = int(d.write_data.value)
                assert word == ref.words[-1]
                memory[int(d.write_addr.value)] = word
            await edge(d)
            assert int(d.frozen.value) == ref.frozen, t
            assert int(d.valid_count.value) == len(ref.events)
            assert int(d.newest_time.value) == ref.last_cycle
        count = int(d.valid_count.value)
        oldest = int(d.write_addr.value) if count == 256 else 0
        assert readback(memory, oldest, count, ref.last_cycle) == list(
            zip([t for t, _ in ref.timeline()], ref.words))


@cocotb.test()
async def quiet_extension_counts_as_post_word(d):
    d.rst_n.value = d.tick.value = d.start.value = 1
    d.trigger.value = d.freeze.value = d.channels.value = d.timestamp.value = 0
    d.timeout_cycles.value = 100000
    d.post_limit.value = 1
    d.pins.value = 1
    cocotb.start_soon(Clock(d.clk, 20, unit="ns").start())
    await FallingEdge(d.clk)
    d.start.value = 0
    d.trigger.value = 1
    await FallingEdge(d.clk)
    d.trigger.value = 0
    await ClockCycles(d.clk, 65534, rising=False)
    assert int(d.write_data.value) == 0xFFFF00FF
    assert int(d.write_en.value)
    await FallingEdge(d.clk)
    assert int(d.frozen.value) and int(d.freeze_reason.value) == 2
