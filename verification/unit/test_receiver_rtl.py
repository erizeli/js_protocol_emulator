"""Compare pre-edge receive events and post-edge result pulses against Python."""
import random

import cocotb
from cocotb.triggers import Timer

from model.receiver import Receiver


class Bench:
    def __init__(self, dut):
        self.d = dut
        self.index = 0
        dut.clk.value = 0

    async def configure(self, *, expected=0x53, mask=255, lsb=False, auto=True, reset=False):
        d = self.d
        self.rx = Receiver(expected=expected, mask=mask, lsb_first=lsb, automatic=auto)
        d.expected.value = expected
        d.compare_mask.value = mask
        d.lsb_first.value = lsb
        d.auto_compare.value = auto
        # Assert a sample during reset/start to verify that control takes priority.
        await self.tick(1, compare=True, reset=reset, start=not reset)

    async def tick(self, bit=None, *, compare=False, clear=False, reset=False, start=False):
        d = self.d
        d.rst_n.value = not reset
        d.start.value = start
        d.sample_valid.value = bit is not None
        d.sample_bit.value = bit or 0
        d.sample_compare.value = compare
        d.sample_clear.value = clear
        result = None if reset or start else self.rx.step(bit, compare=compare, clear_rx=clear)
        checked = result is not None and result.mismatch is not None
        failed = checked and result.mismatch
        await Timer(10, unit="ns")
        tag = f"cycle {self.index}, sample {bit}, expected {result}"
        assert int(d.byte_valid.value) == (result is not None), tag
        if result is not None:
            assert int(d.byte_value.value) == result.byte, tag
        assert int(d.mismatch_event.value) == failed, tag
        d.clk.value = 1
        await Timer(10, unit="ns")
        assert int(d.result_valid.value) == checked, tag
        assert int(d.mismatch.value) == failed, tag
        d.clk.value = 0
        self.index += 1

    async def send(self, byte, *, compare=False):
        bits = f"{byte:08b}"
        if self.rx.lsb_first:
            bits = bits[::-1]
        for i, bit in enumerate(bits):
            await self.tick(int(bit), compare=compare and i == 7)


@cocotb.test()
async def all_bytes_both_orders(dut):
    b = Bench(dut)
    for lsb in (False, True):
        await b.configure(lsb=lsb, reset=True)
        for value in range(256):
            await b.send(value)
        await b.tick()


@cocotb.test()
async def all_masks_and_explicit_checks(dut):
    b = Bench(dut)
    for mask in range(256):
        await b.configure(mask=mask, auto=False, reset=mask == 0)
        await b.send(0x53 ^ mask, compare=True)
        await b.send(0x53 ^ (255 ^ mask), compare=True)
        await b.send(0xAC)  # Complete a byte but skip the comparison.
    await b.tick()


@cocotb.test()
async def clear_restart_and_idle_edges(dut):
    b = Bench(dut)
    for lsb in (False, True):
        await b.configure(lsb=lsb, auto=False, reset=True)
        for _ in range(7):
            await b.tick(1, compare=True)
        await b.tick(None, clear=True, compare=True)
        await b.tick(0, clear=True, compare=True)  # Replace the would-be eighth bit.
        for _ in range(7):
            await b.tick(1)
        for reset in (False, True):
            for _ in range(7):
                await b.tick(0)
            await b.configure(lsb=lsb, reset=reset)
            await b.send(0x52)
            await b.tick()


@cocotb.test()
async def randomized_sample_streams(dut):
    rng = random.Random(0x53)
    b = Bench(dut)
    for run in range(16):
        await b.configure(expected=rng.randrange(256), mask=rng.randrange(256),
                          lsb=bool(run & 1), auto=bool(run & 2), reset=run == 0)
        for _ in range(256):
            await b.tick(rng.choice([0, 0, 1, 1, None]), compare=rng.randrange(2),
                         clear=rng.randrange(17) == 0)
        await b.tick()
