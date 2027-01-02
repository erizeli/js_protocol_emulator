"""Combinational RTL versus the host instruction decoder."""
import random

import cocotb
from cocotb.triggers import Timer

from model.instructions import Op, decode


async def check_word(dut, word):
    dut.word.value = word
    await Timer(1, unit="ns")
    assert int(dut.opcode.value) == word >> 29, hex(word)
    try:
        ins = decode(word)
    except ValueError:
        assert int(dut.illegal.value) == 1, f"accepted illegal word {word:#010x}"
        return

    assert int(dut.illegal.value) == 0, f"rejected {ins}"
    fields = dict(bank=ins.bank, pin_mask=ins.mask, pin_value=ins.value,
                  hold_minus_one=ins.hold - 1, slot=ins.slot, clear_rx=ins.clear_rx,
                  compare=ins.compare, source=ins.source, level=ins.level,
                  target=ins.target, marker=ins.marker)
    for name, expected in fields.items():
        actual = int(getattr(dut, name).value)
        assert actual == expected, f"{word:#010x} {name}: {actual} != {expected}"


@cocotb.test()
async def field_boundaries(dut):
    for op in Op:
        base = op << 29
        await check_word(dut, base)
        for bit in range(29):
            await check_word(dut, base | (1 << bit))
    for op in (Op.BRANCH, Op.WAIT):
        for source in range(16):
            for level in range(2):
                word = (op << 29) | (source << 25) | (level << 24)
                await check_word(dut, word)
                await check_word(dut, word | 255)
    for word in (0x2FFFFFFF, 0x33F3FFFF, 0x4FFFFFFF, 0xE0000200,
                 0xEFFFFFFF, 0xF3F3FFFF, 0xF4000000, 0xF0040000):
        await check_word(dut, word)


@cocotb.test()
async def randomized_words(dut):
    rng = random.Random(63)
    for _ in range(4096):
        await check_word(dut, rng.getrandbits(32))
