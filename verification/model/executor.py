"""Cycle-level protocol FSM. Inputs are levels observed at the clock edge."""
from dataclasses import dataclass
from typing import Optional

from .assertions import Report
from .instructions import Op, RESULT, check, decode
from .receiver import Reception


@dataclass(frozen=True)
class Cycle:
    index: int
    pc: int
    outputs: int
    enables: int
    stimulus: int
    halted: bool
    marker: Optional[int]
    sample: Optional[int]
    compare: bool
    reception: Optional[Reception] = None
    assertions: Optional[Report] = None

    @property
    def mismatch_event(self):
        """Pulse only on a new failed comparison, independent of the saved result."""
        return self.reception is not None and self.reception.mismatch is True


def _read_pin(pins, unknown, pin):
    if unknown & (1 << pin):
        raise ValueError(f"pin {pin} is floating or in contention")
    return pins >> pin & 1


class Executor:
    def __init__(self, words, *, slots=(), hold_last=False, idle=0, receiver=None,
                 monitor=None, trace=None):
        """Load encoded words and up to four (pin, offset) pairs in slot order."""
        self.program = tuple(decode(word) for word in words)
        if not 1 <= len(self.program) <= 256:
            raise ValueError("expected 1..256 program words")
        check("idle", idle, 63)
        self.slots = tuple((pin, offset) for pin, offset in slots)
        if len(self.slots) > 4:
            raise ValueError("at most four sampling slots")
        for pin, offset in self.slots:
            check("pin", pin, 12)
            check("offset", offset, 255)
        for ins in self.program:
            if ins.op == Op.DRIVE_SAMPLE:
                if ins.slot >= len(self.slots) or self.slots[ins.slot][1] >= ins.hold:
                    raise ValueError("sampling slot missing or offset outside hold")
            if ins.op in (Op.JUMP, Op.BRANCH) and ins.target >= len(self.program):
                raise ValueError("target outside loaded program")
        self.hold_last = hold_last
        self.idle = self.stimulus = idle
        self.outputs = self.enables = 0
        self.pc = self.cycle = self.elapsed = 0
        self.destination = None
        self.trace = trace
        self.monitor = monitor
        self.receiver = receiver
        self.mismatch = None
        self.halted = False

    def _halt(self):
        self.halted = True
        if not self.hold_last:
            self.enables = 0
            self.stimulus = self.idle

    def step(self, pins=0, *, mismatch=None, unknown=0):
        """Return post-edge outputs with the PC executing on this edge.

        Supply mismatch manually only when no receiver is attached.
        A missing result preserves the previous one. The optional unknown mask
        prevents reading floating or contested pins as valid digital levels.
        """
        if self.halted and self.monitor is None:
            raise StopIteration
        if self.trace is not None:
            self.trace.validate(pins, unknown)
        edge = self._execute(pins, mismatch, unknown)
        if self.trace is not None:
            report = edge.assertions
            failure = report.first if report and report.trigger else None
            self.trace.step(pins, unknown=unknown, failure=failure, freeze=edge.halted)
        return edge

    def _execute(self, pins, mismatch, unknown):
        if self.halted:
            # Keep the monitor clock running without replaying the last instruction.
            report = self.monitor.step(pins, unknown=unknown)
            trace = Cycle(self.cycle, self.pc, self.outputs, self.enables, self.stimulus,
                          True, None, None, False, assertions=report)
            self.cycle += 1
            return trace
        if self.pc >= len(self.program):
            raise RuntimeError("fell off loaded program without HALT")
        check("pins", pins, 0x1FFF)
        check("unknown", unknown, 0x1FFF)
        if mismatch is not None:
            if self.receiver is not None:
                raise ValueError("cannot inject mismatch with a receiver attached")
            check("mismatch", mismatch, 1)

        pc = self.pc
        ins = self.program[pc]
        op = ins.op
        marker = sample = None
        compare = False
        next_pc = pc + 1

        if op == Op.HALT:
            self._halt()
            next_pc = pc
        elif op in (Op.DRIVE, Op.OE, Op.DRIVE_SAMPLE):
            if op == Op.DRIVE_SAMPLE:
                pin, offset = self.slots[ins.slot]
                if self.elapsed == offset:
                    sample = _read_pin(pins, unknown, pin)
                    compare = ins.compare
            if self.elapsed == 0:
                bits = ins.value & ins.mask
                if op == Op.OE:
                    self.enables = (self.enables & ~ins.mask) | bits
                elif ins.bank:
                    self.stimulus = (self.stimulus & ~ins.mask) | bits
                else:
                    self.outputs = (self.outputs & ~ins.mask) | bits
            if self.elapsed + 1 < ins.hold:
                next_pc = pc
        elif op == Op.WAIT:
            if _read_pin(pins, unknown, ins.source) != ins.level:
                next_pc = pc
        elif op in (Op.BRANCH, Op.JUMP):
            # Decide on entry, then spend one cycle completing the transfer.
            if self.elapsed == 0:
                if op == Op.JUMP:
                    self.destination = ins.target
                else:
                    if ins.source == RESULT:
                        level = self.mismatch if mismatch is None else mismatch
                    else:
                        level = _read_pin(pins, unknown, ins.source)
                    if level is None:
                        raise RuntimeError("branch before first comparison")
                    self.destination = ins.target if level == ins.level else pc + 1
                next_pc = pc
            else:
                next_pc = self.destination
        elif op == Op.MARK:
            marker = ins.marker

        reception = None
        if self.receiver is not None:
            reception = self.receiver.step(sample, compare=compare, clear_rx=ins.clear_rx)
            if reception is not None:
                mismatch = reception.mismatch
        if mismatch is not None:
            self.mismatch = mismatch
        report = None
        if self.monitor is not None:
            report = self.monitor.step(
                pins, unknown=unknown, marker=marker, byte=reception is not None,
                mismatch=reception is not None and reception.mismatch is True,
            )
            if report.halt:
                self._halt()
                next_pc = pc
        trace = Cycle(self.cycle, pc, self.outputs, self.enables, self.stimulus,
                      self.halted, marker, sample, compare, reception, report)
        self.cycle += 1
        # A jump to itself starts a new instruction even though the PC repeats.
        if op in (Op.BRANCH, Op.JUMP):
            self.elapsed = 1 - self.elapsed
        else:
            self.elapsed = self.elapsed + 1 if next_pc == pc else 0
        self.pc = next_pc
        return trace
