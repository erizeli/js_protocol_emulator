"""Digital pin resolution and clock-edge timing for the protocol FSM."""
from dataclasses import dataclass

from .executor import Cycle
from .instructions import check


ALL_INPUTS = 0x1FFF  # Bidirectional pins 0–7 and monitor inputs 8–12.


@dataclass(frozen=True)
class Drive:
    """A set enable actively drives the corresponding value, otherwise release."""

    enables: int = 0
    value: int = 0

    def __post_init__(self):
        check("enables", self.enables, ALL_INPUTS)
        check("value", self.value, ALL_INPUTS)


@dataclass(frozen=True)
class Levels:
    """Disjoint masks. A pin absent from all three masks is driven low."""

    high: int
    floating: int
    contention: int

    @property
    def unknown(self):
        return self.floating | self.contention


def resolve(chip, *external, pullups=0):
    """Combine strong drivers, then apply weak pull-ups to released lines."""
    check("chip enables", chip.enables, 0xFF)
    check("chip value", chip.value, 0xFF)
    check("pullups", pullups, ALL_INPUTS)
    high = low = 0
    for driver in (chip, *external):
        high |= driver.enables & driver.value
        low |= driver.enables & ~driver.value
    released = ALL_INPUTS & ~(high | low)
    return Levels((high & ~low) | (released & pullups),
                  released & ~pullups, high & low)


@dataclass(frozen=True)
class PinCycle:
    before: Levels
    cycle: Cycle
    after: Levels


class PinModel:
    """Wrap an Executor. Supply every active external driver on each step."""

    def __init__(self, executor, *, pullups=0):
        check("pullups", pullups, ALL_INPUTS)
        self.executor = executor
        self.pullups = pullups

    def step(self, *external, mismatch=None):
        """Sample before the edge, then resolve again with updated outputs."""
        cpu = self.executor
        before = resolve(Drive(cpu.enables, cpu.outputs), *external, pullups=self.pullups)
        cycle = cpu.step(before.high, unknown=before.unknown, mismatch=mismatch)
        after = resolve(Drive(cycle.enables, cycle.outputs), *external, pullups=self.pullups)
        return PinCycle(before, cycle, after)
