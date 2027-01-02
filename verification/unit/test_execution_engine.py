"""Clock-by-clock executor comparison with a one-cycle, single-port program RAM."""
import random

import cocotb
from cocotb.triggers import Timer

from model.executor import Executor
from model.instructions import Instruction as I, Op, RESULT


class Bench:
    def __init__(self, dut):
        self.d = dut
        self.words = []
        dut.clk.value = 0
        for name in ("rst_n", "start", "stop", "assertion_halt", "pins", "idle_value",
                     "hold_last", "slot_pins", "slot_offsets", "result_valid",
                     "mismatch", "program_length", "expected_length", "read_data"):
            getattr(dut, name).value = 0

    async def edge(self, *, settled=False):
        d = self.d
        await Timer(9 if settled else 10, unit="ns")
        # The address sampled now supplies data for the *next* edge.
        response = 0xFFFFFFFF
        if int(d.read_en.value):
            addr = int(d.read_addr.value)
            assert addr < len(self.words), f"out-of-bounds read at {addr}"
            response = self.words[addr]
        d.clk.value = 1
        await Timer(1, unit="ns")
        d.read_data.value = response
        await Timer(9, unit="ns")
        d.clk.value = 0

    async def load(self, words, slots=(), idle=0, hold_last=False, expected=None):
        d = self.d
        if not self.words:
            await self.edge()
        self.words = words
        slots = list(slots) + [(15, 0)] * (4 - len(slots))
        d.slot_pins.value = sum(pin << (4*i) for i, (pin, _) in enumerate(slots))
        d.slot_offsets.value = sum(n << (8*i) for i, (_, n) in enumerate(slots))
        d.program_length.value = len(words)
        d.expected_length.value = len(words) if expected is None else expected
        d.hold_last.value = hold_last
        d.idle_value.value = idle
        d.rst_n.value = 1
        d.start.value = 1
        d.stop.value = d.assertion_halt.value = d.result_valid.value = 0
        await self.edge()
        d.start.value = 0
        await self.edge()
        if expected is None:
            assert int(d.executing.value) == 1

    async def compare(self, words, *, slots=(), idle=0, hold_last=False,
                      inputs=lambda t: 0, results=None, limit=10000):
        d = self.d
        cpu = Executor(words, slots=slots, idle=idle, hold_last=hold_last)
        await self.load(words, slots, idle, hold_last)
        for t in range(limit):
            pins = inputs(t)
            result = (results or {}).get(t)
            d.pins.value = pins
            d.result_valid.value = result is not None
            d.mismatch.value = result or 0
            expected = cpu.step(pins, mismatch=result)
            await Timer(1, unit="ns")
            tag = f"cycle {t}, PC {expected.pc}, word {words[expected.pc]:08x}"
            assert int(d.executing.value), tag
            assert int(d.pc.value) == expected.pc, tag
            sample = int(d.sample_bit.value) if int(d.sample_valid.value) else None
            marker = int(d.marker_id.value) if int(d.marker_valid.value) else None
            assert (sample, marker) == (expected.sample, expected.marker), tag
            assert int(d.sample_compare.value) == expected.compare, tag
            clear = expected.sample is not None and cpu.program[expected.pc].clear_rx
            assert int(d.sample_clear.value) == clear, tag
            await self.edge(settled=True)
            for name in ("outputs", "enables", "stimulus", "halted"):
                assert int(getattr(d, name).value) == getattr(expected, name), (tag, name)
            assert int(d.fault.value) == 0, tag
            assert int(d.pc.value) == cpu.pc, tag
            if expected.halted:
                return
        raise AssertionError("program did not halt")


@cocotb.test()
async def uart_and_maximum_holds(dut):
    b = Bench(dut)
    low, high = 0x201001B1, 0x201011B1
    await b.compare([0x20101000, 0x401011B1, low, high, high, low, low,
                     high, low, high, low, high, 0], hold_last=True)
    await b.compare([0x2FFFFFFF, 0x4FFFF000, 0xF3F3FFFF, 0xE0000200, 0],
                    slots=[(0, 0), (1, 1), (2, 2), (12, 255)],
                    inputs=lambda t: t & 8191, idle=12)


@cocotb.test()
async def waits_redirects_and_result_lifetime(dut):
    b = Bench(dut)
    # WAIT through several cycles, then branch to self until the condition flips.
    # The branch input changes on its second edge and must not change its decision.
    await b.compare([0x79000000, 0x81000001, 0xC0000000, 0xA0000005, 0x40101000, 0],
                    inputs=lambda t: 4096 if t == 4 else int(t == 5))
    # Bypass a fresh result, then branch on its saved value, then replace it.
    branch = lambda level, target: I(Op.BRANCH, source=RESULT, level=level, target=target).encode()
    words = [branch(1, 2), 0, 0xC00000FF, branch(1, 5), 0, branch(0, 7), 0, 0xC0000001, 0]
    await b.compare(words, results={0: 1, 5: 0})
    await b.compare([0x60000000, 0x60000000, 0xC0000001, 0])


@cocotb.test()
async def spi_and_i2c_timing(dut):
    b = Bench(dut)
    # Mode 0, 25 ticks per half-cycle, sample once at offset 12.
    spi = [0x20404000, 0x40707018]
    for bit in "01010011":
        spi += [I(Op.DRIVE, mask=7, value=int(bit), hold=25).encode(),
                I(Op.DRIVE_SAMPLE, mask=2, value=2, hold=25, compare=True).encode()]
    spi += [0x20200018, 0x20404018, 0]
    await b.compare(spi, slots=[(3, 12)], hold_last=True,
                    inputs=lambda t: 8 if 26 <= t < 426 and (t - 26) // 50 % 2 else 0)

    # I2C ACK phase. Release data and clock, wait out stretching, then
    # branch on the target's SDA level. NACK emits a separate marker.
    words = [I(Op.OE, mask=3, value=3, hold=5),
             I(Op.OE, mask=1, hold=245), I(Op.OE, mask=2),
             I(Op.WAIT, source=1, level=1), I(Op.DRIVE, hold=125),
             I(Op.BRANCH, source=0, level=1, target=7), I(Op.HALT),
             I(Op.MARK, marker=2), I(Op.HALT)]
    for nack in (0, 1):
        await b.compare([ins.encode() for ins in words],
                        inputs=lambda t: (2 if t >= 281 else 0) | nack)


@cocotb.test()
async def randomized_programs(dut):
    b = Bench(dut)
    rng = random.Random(1701)
    slots = [(0, 0), (7, 1), (8, 2), (12, 3)]
    for trial in range(12):
        words = []
        for pc in range(255):
            op = rng.choice([Op.DRIVE, Op.OE, Op.MARK, Op.DRIVE_SAMPLE,
                             Op.BRANCH, Op.WAIT, Op.JUMP])
            if op in (Op.DRIVE, Op.OE, Op.DRIVE_SAMPLE):
                bank = 0 if op == Op.OE else rng.randrange(2)
                size = 64 if bank else 256
                slot = rng.randrange(4) if op == Op.DRIVE_SAMPLE else 0
                ins = I(op, bank=bank, mask=rng.randrange(size), value=rng.randrange(size),
                        hold=rng.randint(slot + 1, 8), slot=slot,
                        compare=op == Op.DRIVE_SAMPLE and rng.randrange(2),
                        clear_rx=op == Op.DRIVE_SAMPLE and rng.randrange(2))
            elif op == Op.MARK:
                ins = I(op, marker=rng.randrange(256))
            elif op == Op.WAIT:
                ins = I(op, source=rng.randrange(13), level=rng.randrange(2))
            else:
                target = min(255, pc + rng.randint(1, 4))
                ins = I(op, target=target) if op == Op.JUMP else I(
                    op, target=target, source=rng.randrange(13), level=rng.randrange(2))
            words.append(ins.encode())
        await b.compare(words + [0], slots=slots, idle=trial, hold_last=trial % 2,
                        inputs=lambda t: rng.randrange(8192), limit=3000)


@cocotb.test()
async def faults_and_speculation(dut):
    b = Bench(dut)
    # Invalid sequential word is prefetched but never executed.
    await b.load([0xA0000002, 0xFFFFFFFF, 0])
    for _ in range(3):
        await b.edge()
    assert int(dut.halted.value) and not int(dut.fault.value)

    for words, code in [([0x50001000], 2), ([0xA0000001], 3),
                        ([0x9B000000], 4), ([0xE0101000], 5)]:
        await b.load(words, hold_last=True)
        await b.edge()
        assert int(dut.halted.value) and int(dut.fault.value) == code
        assert not int(dut.outputs.value) and not int(dut.sample_valid.value)
    await b.load([0xE0101000], slots=[(1, 1)])
    await b.edge()
    assert int(dut.fault.value) == 5
    for expected in (0, 2):
        await b.load([0x40101000], expected=expected)
        assert int(dut.fault.value) == 1 and not int(dut.enables.value)
    # 256 one-cycle instructions must not wrap the PC back to address zero.
    await b.load([0xC0000000]*256)
    for _ in range(256):
        await b.edge()
    assert int(dut.pc.value) == 256 and not int(dut.marker_valid.value)
    await b.edge()
    assert int(dut.halted.value) and int(dut.fault.value) == 3


@cocotb.test()
async def stop_restart_assertion_and_reset(dut):
    b = Bench(dut)
    for hold in (False, True):
        await b.load([0x40101000, 0x61000000, 0], idle=7, hold_last=hold)
        await b.edge()
        await b.edge()
        dut.stop.value = 1
        await b.edge()
        assert int(dut.halted.value) and int(dut.enables.value) == hold
        await b.load([0x40101000, 0], hold_last=hold)
        dut.assertion_halt.value = 1
        await b.edge()
        assert int(dut.halted.value) and int(dut.enables.value) == hold
    # Restart during a long hold must flush both prefetch and result state.
    await b.load([0x201010FF, 0xC0000007])
    dut.result_valid.value = 1
    dut.mismatch.value = 1
    await b.edge()
    await b.load([0x9B000000])
    await b.edge()
    assert int(dut.fault.value) == 4 and not int(dut.outputs.value)
    await b.load([0x201010FF, 0])
    await b.edge()
    dut.rst_n.value = 0
    await b.edge()
    assert not any(int(sig.value) for sig in (dut.outputs, dut.enables, dut.executing,
                                              dut.halted, dut.fault, dut.read_en))
