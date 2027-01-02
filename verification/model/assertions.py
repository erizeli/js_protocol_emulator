"""Four independent, clocked assertion slots. See docs/assertions.md."""
from dataclasses import dataclass
from typing import Optional, Tuple

from .instructions import check


@dataclass(frozen=True)
class Event:
    """A marker, receiver pulse or transition into a masked pin pattern."""

    kind: str
    value: int = 0
    mask: int = 0

    def __post_init__(self):
        if self.kind == "pattern":
            check("mask", self.mask, 0x1FFF)
            check("pattern", self.value, 0x1FFF)
            if not self.mask or self.value & ~self.mask:
                raise ValueError("pattern needs a nonempty mask covering its value")
        elif self.kind in ("marker", "byte", "mismatch"):
            check("value", self.value, 255 if self.kind == "marker" else 0)
            check("mask", self.mask, 0)
        else:
            raise ValueError(f"unknown event {self.kind!r}")

    @classmethod
    def rising(cls, pin):
        check("pin", pin, 12)
        return cls("pattern", 1 << pin, 1 << pin)

    @classmethod
    def falling(cls, pin):
        check("pin", pin, 12)
        return cls("pattern", 0, 1 << pin)

    def fires(self, previous, pins, unknown, marker, byte, mismatch):
        if self.kind == "marker":
            return marker == self.value
        if self.kind == "byte":
            return byte
        if self.kind == "mismatch":
            return mismatch
        if previous is None:
            return False
        old, old_unknown = previous
        return (not ((unknown | old_unknown) & self.mask)
                and old & self.mask != self.value and pins & self.mask == self.value)


@dataclass(frozen=True)
class Deadline:
    request: Event
    response: Event
    cycles: int
    overlap: str = "fail"
    halt: bool = False

    def __post_init__(self):
        if not isinstance(self.cycles, int) or not 1 <= self.cycles <= 0xFFFFFF:
            raise ValueError("deadline must be a positive number of cycles")
        if self.overlap not in ("fail", "ignore"):
            raise ValueError("overlap must be fail or ignore")


@dataclass(frozen=True)
class Count:
    event: Event
    expected: int
    end: Optional[Event] = None
    halt: bool = False

    def __post_init__(self):
        if not isinstance(self.expected, int) or not 0 <= self.expected <= 0xFFFFFF:
            raise ValueError("expected count must be nonnegative")


@dataclass(frozen=True)
class Balance:
    request: Event
    response: Event
    end: Optional[Event] = None
    halt: bool = False


@dataclass(frozen=True)
class Failure:
    cycle: int
    slot: int
    reason: str


@dataclass(frozen=True)
class Report:
    failures: Tuple[Failure, ...]
    first: Optional[Failure]
    trigger: bool
    halt: bool


class AssertionEngine:
    def __init__(self, *rules, width=24):
        if not 1 <= width <= 24:
            raise ValueError("width must be 1..24")
        self.maximum = (1 << width) - 1
        if len(rules) > 4:
            raise ValueError("at most four assertion slots")
        for rule in rules:
            if not isinstance(rule, (Deadline, Count, Balance)):
                raise ValueError("unknown rule")
            check("halt", rule.halt, 1)
            sources = (rule.event,) if isinstance(rule, Count) else (rule.request, rule.response)
            if not isinstance(rule, Deadline) and rule.end is not None:
                sources += (rule.end,)
            if not all(isinstance(source, Event) for source in sources):
                raise ValueError("expected an Event source")
        self.rules = rules
        self.reset()

    def reset(self):
        """Rearm all slots for a new run, preserving the configuration."""
        self.cycle = 0
        self.previous = None
        self.first = None
        self.first_mask = 0
        self.locked = [False] * len(self.rules)
        self.due = [None] * len(self.rules)
        self.counts = [0] * len(self.rules)

    def step(self, pins=0, *, unknown=0, marker=None, byte=False, mismatch=False):
        """Evaluate the same observation in every slot before applying actions."""
        check("pins", pins, 0x1FFF)
        check("unknown", unknown, 0x1FFF)
        if marker is not None:
            check("marker", marker, 255)
        check("byte", byte, 1)
        check("mismatch", mismatch, 1)

        def fired(source):
            return source.fires(self.previous, pins, unknown, marker, byte, mismatch)

        failures = []
        for slot, rule in enumerate(self.rules):
            if isinstance(rule, Deadline):
                reason = self._deadline(slot, rule, fired(rule.request), fired(rule.response))
            else:
                end = rule.end is not None and fired(rule.end)
                if self.locked[slot]:
                    reason = None
                elif isinstance(rule, Count):
                    hit = fired(rule.event)
                    self.counts[slot] += int(hit)
                    reason = None
                    if self.counts[slot] > rule.expected and hit:
                        reason = "extra event"
                    elif end and self.counts[slot] < rule.expected:
                        reason = "missing event"
                else:
                    self.counts[slot] += int(fired(rule.request))
                    reason = None
                    if fired(rule.response):
                        if self.counts[slot]:
                            self.counts[slot] -= 1
                        else:
                            reason = "extra response"
                    if end and self.counts[slot]:
                        reason = "missing response"
                if self.counts[slot] > self.maximum:
                    self.counts[slot] = self.maximum
                    self.locked[slot] = True
                    reason = "overflow"
                if end:
                    self.locked[slot] = False
                    self.counts[slot] = 0
            if reason:
                failures.append(Failure(self.cycle, slot, reason))

        trigger = self.first is None and bool(failures)
        if trigger:
            self.first = failures[0]
            self.first_mask = sum(1 << f.slot for f in failures)
        self.previous = (pins, unknown)
        self.cycle += 1
        halt = any(self.rules[f.slot].halt for f in failures)
        return Report(tuple(failures), self.first, trigger, halt)

    def _deadline(self, slot, rule, request, response):
        due = self.due[slot]
        if due is None:
            if request and not response:
                self.due[slot] = self.cycle + rule.cycles
        elif response:
            # Complete the old request first, then accept a simultaneous new one.
            self.due[slot] = self.cycle + rule.cycles if request else None
        elif self.cycle >= due:
            self.due[slot] = None
            return "timeout"
        elif request and rule.overlap == "fail":
            return "overlap"
        return None
