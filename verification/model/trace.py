"""Circular trace of selected inputs, with first-failure trigger metadata."""
from collections import deque

from .events import Event
from .instructions import check


MAX_DELTA = 0xFFFF


class TraceCapture:
    """One step per clock. Channel order maps physical pin IDs to bits 0..7."""

    def __init__(self, channels, *, post_events, timeout, depth=256):
        self.channels = tuple(channels)
        if not 1 <= len(self.channels) <= 8:
            raise ValueError("select 1..8 channels")
        for pin in self.channels:
            check("pin", pin, 12)
        if len(set(self.channels)) != len(self.channels):
            raise ValueError("duplicate trace channel")
        check("depth", depth, 256)
        if not depth:
            raise ValueError("depth must be positive")
        check("post_events", post_events, depth)
        if not isinstance(timeout, int) or not 1 <= timeout <= 0xFFFFFF:
            raise ValueError("timeout must be a positive cycle count")
        self.selected = sum(1 << pin for pin in self.channels)
        self.post_events = post_events
        self.timeout = timeout
        self._entries = deque(maxlen=depth)
        self.reset()

    def reset(self):
        """Rearm with a new cycle-zero baseline and the same configuration."""
        self._entries.clear()
        self.cycle = 0
        self.base_cycle = self.last_cycle = 0
        self.base_value = self.previous = None
        self.failure = None
        self.post_count = 0
        self.freeze_cycle = self.freeze_reason = None

    @property
    def frozen(self):
        return self.freeze_cycle is not None

    @property
    def events(self):
        """Oldest first. Deltas are relative to base_cycle, then the prior entry."""
        return tuple(self._entries)

    @property
    def words(self):
        return tuple((e.delta_time << 16) | (e.pin_mask << 8) | e.pin_value
                     for e in self._entries)

    def timeline(self):
        """Yield absolute cycle and event pairs, including timing extensions."""
        at = self.base_cycle
        for event in self.events:
            at += event.delta_time
            yield at, event

    def validate(self, pins, unknown):
        """Reject unresolved selected pins before the executor commits an edge."""
        if self.frozen:
            return
        check("pins", pins, 0x1FFF)
        check("unknown", unknown, 0x1FFF)
        if unknown & self.selected:
            raise ValueError("floating or contested trace input")

    def step(self, pins, *, unknown=0, failure=None, freeze=False):
        """Supply the first Failure on its trigger edge, even for a silent bus."""
        if self.frozen:
            return
        self.validate(pins, unknown)
        if failure is not None and self.failure is None and failure.cycle != self.cycle:
            raise ValueError("trigger timestamp must match the current trace cycle")
        value = sum(((pins >> pin) & 1) << bit for bit, pin in enumerate(self.channels))
        if self.previous is None:
            self.base_value = value
        else:
            mask = self.previous ^ value
            delta = self.cycle - self.last_cycle
            if mask or delta == MAX_DELTA:
                if len(self._entries) == self._entries.maxlen:
                    # Move the reconstruction baseline past the evicted word.
                    oldest = self._entries[0]
                    self.base_cycle += oldest.delta_time
                    self.base_value = oldest.pin_value
                self._entries.append(Event(delta, mask, value))
                self.last_cycle = self.cycle
                if self.failure is not None:
                    self.post_count += 1
        self.previous = value

        if self.failure is None:
            self.failure = failure
        if self.failure is not None:
            if self.post_count >= self.post_events:
                self.freeze_reason = "events"
            elif self.cycle - self.failure.cycle >= self.timeout:
                self.freeze_reason = "timeout"
            if self.freeze_reason:
                self.freeze_cycle = self.cycle
        elif freeze:
            self.freeze_reason = "manual"
            self.freeze_cycle = self.cycle
        self.cycle += 1
