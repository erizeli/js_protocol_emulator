"""Complete chip tests using only the external Tiny Tapeout signals."""
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, RisingEdge, ReadOnly

from model.assertions import Count, Deadline, Event
from model.host import (WRITE, READ, TRACE, LOAD, CONTROL, START, STOP, RESTART, FREEZE,
                        STATUS, PC, RX, HISTORY, NEWEST, FAILURE, TIMES, descriptor, readback)
from model.instructions import Instruction as I, Op, RESULT


class Host:
    def __init__(self, d):
        self.d = d
        self.monitor = 0

    async def init(self):
        d = self.d
        d.ena.value = 1
        d.ui_in.value = 4
        d.uio_in.value = 0
        d.rst_n.value = 0
        cocotb.start_soon(Clock(d.clk, 20, unit="ns").start())
        await self.wait(4)
        d.rst_n.value = 1
        await self.wait(6)

    async def wait(self, n):
        await ClockCycles(self.d.clk, n, rising=False)

    async def transaction(self, cmd, addr, words, partial=0):
        d = self.d
        output = []
        for part, size in [(cmd << 8 | addr, 16)] + [(w, 32) for w in words] + [(0, partial)]:
            value = 0
            for i in reversed(range(size)):
                bit = (part >> i) & 1
                d.ui_in.value = self.monitor | bit
                await self.wait(6)
                d.ui_in.value = self.monitor | bit | 2
                value = value * 2 + (int(d.uo_out.value) & 1)
                await self.wait(6)
            if size == 32:
                output.append(value)
        d.ui_in.value = self.monitor
        await self.wait(6)
        d.ui_in.value = self.monitor | 4
        await self.wait(6)
        return output

    async def write(self, addr, value):
        await self.transaction(WRITE, addr, [value])

    async def read(self, addr):
        return (await self.transaction(READ, addr, [0]))[0]

    async def launch(self, words):
        await self.transaction(LOAD, 0, words)
        await self.write(CONTROL, START | len(words) << 8)

    async def rule(self, slot, rule):
        for i, word in enumerate(descriptor(rule)):
            await self.write(8 + 4*slot + i, word)


@cocotb.test()
async def load_wait_protection_and_restart(d):
    h = Host(d)
    await h.init()
    assert await h.read(STATUS) == 0
    await h.write(0, 64)
    words = [0x20101000, 0x40101000, 0x61000000, 0]
    await h.transaction(LOAD, 0, words[:2], partial=11)
    await h.write(CONTROL, START | 4 << 8)
    status = await h.read(STATUS)
    assert status >> 23 == 2 and status & 128 and not status & 4
    await h.transaction(LOAD, 2, words[2:])
    await h.write(CONTROL, START | 4 << 8)
    assert int(d.uio_oe.value) == int(d.uio_out.value) == 1
    assert await h.read(STATUS) & 4
    await h.write(0, 0)
    await h.transaction(LOAD, 0, [0])
    assert await h.read(0) == 64
    assert (await h.read(STATUS)) >> 23 == 4
    await h.write(CONTROL, FREEZE)
    assert (await h.read(STATUS)) & 20 == 20
    await h.write(CONTROL, STOP)
    assert (await h.read(STATUS)) & 28 == 24
    d.uio_in.value = 1
    await h.write(CONTROL, RESTART)
    assert (await h.read(STATUS)) & 156 == 24
    d.ena.value = 0
    await h.wait(3)
    assert int(d.uio_oe.value) == 0
    d.ena.value = 1
    await h.wait(6)
    assert await h.read(STATUS) == 0


@cocotb.test()
async def sample_compare_branch_trigger_and_timeout(d):
    h = Host(d)
    await h.init()
    await h.write(0, 1 << 9)
    await h.write(1, 0)
    await h.write(3, 0xff01)
    await h.write(5, 3)
    await h.write(6, 30)
    await h.rule(0, Count(Event("mismatch"), 0))
    await h.rule(3, Count(Event("byte"), 0))
    branch = I(Op.BRANCH, source=RESULT, level=1, target=10).encode()
    pulses = []

    async def watch():
        while True:
            await RisingEdge(d.clk)
            await ReadOnly()
            if int(d.uo_out.value) & 128:
                pulses.append(1)

    watcher = cocotb.start_soon(watch())
    await h.launch([0xE0000000]*8 + [branch, 0, 0x30101000, 0])
    await h.wait(40)
    watcher.cancel()
    assert len(pulses) == 1
    assert await h.read(RX) == 0x700
    assert await h.read(PC) == 11 << 3
    assert await h.read(FAILURE) == 7
    assert (await h.read(TIMES)) >> 16 == 3 << 2
    status = await h.read(STATUS)
    assert (status >> 9) & 15 == 9 and status & 60 == 56
    assert (await h.read(HISTORY)) >> 25 == 3


@cocotb.test()
async def deadline_halts_wait_and_freezes_after_silence(d):
    h = Host(d)
    await h.init()
    await h.rule(2, Deadline(Event("marker", 5), Event.rising(12), 20, halt=True))
    await h.write(5, 2)
    await h.write(6, 100)
    await h.launch([0xC0000005, 0x79000000, 0])
    await h.wait(130)
    assert await h.read(FAILURE) == 20
    assert await h.read(TIMES) >> 16 == 6
    assert (await h.read(STATUS)) & 60 == 56
    assert (await h.read(HISTORY)) == 3 << 25


@cocotb.test()
async def capture_edit_and_replay(d):
    h = Host(d)
    await h.init()
    await h.launch([0x61000000, 0])
    for pins, delay in [(2, 3), (6, 1), (4, 1), (5, 10)]:
        d.uio_in.value = pins
        await h.wait(delay)
    meta = await h.read(HISTORY)
    assert meta & 511 == 4
    newest = await h.read(NEWEST)
    raw = await h.transaction(TRACE, 0, [0]*4)
    entries = readback(raw, 0, 4, newest)
    assert [w & 255 for _, w in entries] == [2, 6, 4, 5]
    assert [w >> 16 for w in raw[1:]] == [3, 1, 1]
    assert entries[0][0] + 5 == newest
    # Change the first delay and invert one captured channel in the replay.
    raw[0] = (raw[0] & 65535) | (4 << 16)
    raw[1] ^= 4
    await h.write(0, 0xc0)
    await h.write(7, 0x0700)
    observed = []

    async def observe():
        while True:
            await FallingEdge(d.clk)
            if int(d.uio_oe.value) == 7:
                observed.append(int(d.uio_out.value))

    task = cocotb.start_soon(observe())
    await h.launch(raw)
    await h.wait(12)
    task.cancel()
    assert observed[:10] == [0]*4 + [2]*3 + [2, 0, 1], observed
    assert (await h.read(STATUS)) & 92 == 88


async def physical_run(d, program, peer, rules, channels, *, slot, pullups, limit,
                       lsb=False, hold_last=False, post_timeout=100):
    """Drive a peer from physical pin levels. The chip synchronizes its own inputs."""
    from model.pins import Drive, resolve
    h = Host(d)
    await h.init()
    await h.write(0, 512 | int(lsb) << 8 | int(hold_last) << 6)
    await h.write(1, 0xfff0 | slot[0])
    await h.write(2, slot[1])
    await h.write(3, 0xff53)
    await h.write(4, sum(pin << (4*i) for i, pin in enumerate(list(channels)
                                                              + [15]*(8-len(channels)))))
    await h.write(5, 2)
    await h.write(6, post_timeout)
    for i, rule in enumerate(rules):
        await h.rule(i, rule)
    await h.transaction(LOAD, 0, [ins.encode() for ins in program])
    errors = []

    async def wire():
        previous = None
        for t in range(limit + 650):
            chip = Drive(int(d.uio_oe.value), int(d.uio_out.value))
            external = peer(t, previous)
            bus = resolve(chip, external, pullups=pullups)
            if bus.contention:
                errors.append(t)
            d.uio_in.value = bus.high
            await FallingEdge(d.clk)
            actual = Drive(int(d.uio_oe.value), int(d.uio_out.value))
            previous = resolve(actual, external, pullups=pullups).high

    device = cocotb.start_soon(wire())
    await h.write(CONTROL, START | len(program) << 8)
    await device
    assert not errors
    status = await h.read(STATUS)
    assert status & 28 == 24, hex(status)
    assert (await h.read(PC)) & 7 == 0
    return (status >> 9) & 15, await h.read(RX)


@cocotb.test()
async def uart_pin_transaction(d):
    from integration.protocols import uart
    assert await uart(runner=lambda *a, **kw: physical_run(d, *a, **kw)) == (0, 0x553)


@cocotb.test()
async def uart_pin_corrupt_data(d):
    from integration.protocols import uart
    assert await uart(reply=0x43, runner=lambda *a, **kw: physical_run(d, *a, **kw)) == (2, 0x743)


@cocotb.test()
async def uart_pin_missing_stop(d):
    from integration.protocols import uart
    assert await uart(bad_stop=True, runner=lambda *a, **kw: physical_run(d, *a, **kw)) == (4, 0x553)


@cocotb.test()
async def uart_pin_silent_peer(d):
    from integration.protocols import uart
    assert await uart(reply=None, runner=lambda *a, **kw: physical_run(d, *a, **kw)) == (1, 0)
    assert ((await Host(d).read(TIMES)) >> 18) & 7 == 1  # timeout


@cocotb.test()
async def spi_pin_mode_zero(d):
    from integration.protocols import spi
    assert await spi(runner=lambda *a, **kw: physical_run(d, *a, **kw)) == (0, 0x553)


@cocotb.test()
async def spi_pin_extra_clock(d):
    from integration.protocols import spi
    assert await spi(extra_clock=True, runner=lambda *a, **kw: physical_run(d, *a, **kw)) == (1, 0x553)


@cocotb.test()
async def spi_pin_corrupt_miso(d):
    from integration.protocols import spi
    assert await spi(reply=0x52, runner=lambda *a, **kw: physical_run(d, *a, **kw)) == (2, 0x752)


@cocotb.test()
async def spi_pin_delayed_miso_margins(d):
    from integration.protocols import spi
    # Early sample misses the delayed reply (2-FF sync adds latency beyond model offset 8).
    mask, rx = await spi(delay=32, sample_offset=2,
                         runner=lambda *a, **kw: physical_run(d, *a, **kw))
    assert mask == 2 and (rx & 0x700) == 0x700 and (rx & 0xff) != 0x53
    # Late sample captures the settled byte cleanly.
    assert await spi(delay=32, sample_offset=16,
                     runner=lambda *a, **kw: physical_run(d, *a, **kw)) == (0, 0x553)


@cocotb.test()
async def i2c_pin_read_clean(d):
    from integration.protocols import i2c
    assert await i2c(runner=lambda *a, **kw: physical_run(d, *a, **kw)) == (0, 0x553)


@cocotb.test()
async def i2c_pin_stretched_read(d):
    from integration.protocols import i2c
    assert await i2c(stretch=30, runner=lambda *a, **kw: physical_run(d, *a, **kw)) == (0, 0x553)


@cocotb.test()
async def i2c_pin_address_nack(d):
    from integration.protocols import i2c
    assert await i2c(nack=True, runner=lambda *a, **kw: physical_run(d, *a, **kw)) == (2, 0)


@cocotb.test()
async def i2c_pin_corrupt_reply(d):
    from integration.protocols import i2c
    assert await i2c(reply=0x43, runner=lambda *a, **kw: physical_run(d, *a, **kw)) == (4, 0x743)


@cocotb.test()
async def i2c_pin_stuck_clock(d):
    from integration.protocols import i2c
    assert await i2c(stretch=None, runner=lambda *a, **kw: physical_run(d, *a, **kw)) == (1, 0)
    assert ((await Host(d).read(TIMES)) >> 18) & 7 == 1  # timeout


@cocotb.test()
async def full_program_bank_no_wrap_and_fault_recovery(d):
    h = Host(d)
    await h.init()
    # The 257th word must not overwrite address zero. Jump to the last word.
    await h.transaction(LOAD, 0, [0xA00000FF] + [0xFFFFFFFF]*254 + [0, 0xFFFFFFFF])
    assert (await h.read(STATUS)) >> 23 == 256
    await h.write(CONTROL, START | 256 << 8)
    assert await h.read(PC) == 255 << 3
    await h.launch([0xFFFFFFFF])
    assert await h.read(PC) == 2
    assert (await h.read(STATUS)) & 28 == 24
    await h.launch([0])
    assert await h.read(PC) == 0


@cocotb.test()
async def mode_change_clears_validated_for_restart(d):
    h = Host(d)
    await h.init()
    await h.launch([0x20101000, 0x40101000, 0])
    assert (await h.read(STATUS)) & 2  # validated
    # Changing non-mode bits preserves RESTART for parameter sweeps.
    await h.write(0, 64)
    assert (await h.read(STATUS)) & 2
    # Switching replay mode invalidates RESTART until reloaded or STARTed.
    await h.write(0, 64 | 128)
    assert not ((await h.read(STATUS)) & 2)
    await h.write(CONTROL, RESTART)
    status = await h.read(STATUS)
    assert (status & 128) and not (status & 4) and not (status & 2)
    # Switching back keeps validated cleared; an explicit START re-validates.
    await h.write(0, 64)
    assert not ((await h.read(STATUS)) & 2)
    await h.write(CONTROL, START | 3 << 8)
    status = await h.read(STATUS)
    assert (status & 2) and not (status & 128)
