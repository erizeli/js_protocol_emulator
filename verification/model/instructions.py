"""32-bit protocol instructions. Durations in the API are actual cycles."""
from dataclasses import dataclass
from enum import IntEnum


class Op(IntEnum):
    HALT = 0
    DRIVE = 1
    OE = 2
    WAIT = 3
    BRANCH = 4
    JUMP = 5
    MARK = 6
    DRIVE_SAMPLE = 7


RESULT = 13  # BRANCH source, 1 means mismatch.


def check(name, value, maximum):
    if not isinstance(value, int) or not 0 <= value <= maximum:
        raise ValueError(f"{name} must be an integer in 0..{maximum}, got {value!r}")


@dataclass(frozen=True)
class Instruction:
    op: Op
    bank: int = 0
    mask: int = 0
    value: int = 0
    hold: int = 1
    slot: int = 0
    compare: bool = False
    source: int = 0
    level: int = 0
    target: int = 0
    marker: int = 0
    clear_rx: bool = False

    def encode(self):
        """Reject out-of-range operands and fields belonging to other opcodes."""
        op = Op(self.op)
        word = op << 29
        if op in (Op.DRIVE, Op.OE, Op.DRIVE_SAMPLE):
            # if op is a drive, oe, or drive-sample instruction, check the bank, mask, value, and hold fields
            check("bank", self.bank, 0 if op == Op.OE else 1)
            limit = 0x3F if self.bank else 0xFF
            check("mask", self.mask, limit)
            check("value", self.value, limit)
            check("hold", self.hold, 256 if op == Op.DRIVE_SAMPLE else 4096)
            if self.hold == 0:
                raise ValueError("hold must be positive")
            word |= self.bank << 28 | self.mask << 20 | self.value << 12 | (self.hold - 1)
            if op == Op.DRIVE_SAMPLE:
                check("slot", self.slot, 3)
                check("compare", self.compare, 1)
                check("clear_rx", self.clear_rx, 1)
                word |= self.slot << 10 | self.clear_rx << 9 | self.compare << 8
        if op in (Op.WAIT, Op.BRANCH):
            check("source", self.source, RESULT if op == Op.BRANCH else 12)
            check("level", self.level, 1)
            word |= self.source << 25 | self.level << 24
        if op in (Op.BRANCH, Op.JUMP):
            check("target", self.target, 255)
            word |= self.target
        if op == Op.MARK:
            check("marker", self.marker, 255)
            word |= self.marker
        if _unpack(word) != self:
            raise ValueError(f"unused operand supplied for {op.name}")
        return word


def _unpack(word):
    op = Op(word >> 29)
    if op in (Op.DRIVE, Op.OE, Op.DRIVE_SAMPLE):
        sample = op == Op.DRIVE_SAMPLE
        return Instruction(
            op, bank=word >> 28 & 1, mask=word >> 20 & 255, value=word >> 12 & 255,
            hold=1 + (word & (255 if sample else 4095)),
            slot=word >> 10 & 3 if sample else 0,
            clear_rx=bool(word & 0x200) if sample else False,
            compare=bool(word & 0x100) if sample else False,
        )
    if op in (Op.WAIT, Op.BRANCH):
        return Instruction(op, source=word >> 25 & 15, level=word >> 24 & 1,
                           target=word & 255 if op == Op.BRANCH else 0)
    if op == Op.JUMP:
        return Instruction(op, target=word & 255)
    if op == Op.MARK:
        return Instruction(op, marker=word & 255)
    return Instruction(op)


def decode(word):
    check("word", word, 0xFFFFFFFF)
    instruction = _unpack(word)
    if instruction.encode() != word:
        raise ValueError(f"reserved bits set in 0x{word:08X}")
    return instruction
