"""Eight-sample receive register and masked byte comparison (D33–D38)."""
from dataclasses import dataclass
from typing import Optional

from .instructions import check


@dataclass(frozen=True)
class Reception:
    """One completed byte. None means the comparison was skipped."""

    byte: int
    mismatch: Optional[bool]


class Receiver:
    """One serial stream per run. Only actual sample strobes advance the byte."""

    def __init__(self, *, expected, mask=0xFF, lsb_first=False, automatic=True):
        check("expected", expected, 255)
        check("mask", mask, 255)
        check("lsb_first", lsb_first, 1)
        check("automatic", automatic, 1)
        self.expected = expected
        self.mask = mask
        self.lsb_first = lsb_first
        self.automatic = automatic
        self.count = 0
        self.shift = 0

    def step(self, sample=None, *, compare=False, clear_rx=False) -> Optional[Reception]:
        """Emit a byte only on sample eight. Earlier compare flags do not arm it."""
        check("compare", compare, 1)
        if sample is None:
            return None
        check("sample", sample, 1)
        check("clear_rx", clear_rx, 1)
        if clear_rx:
            self.shift = self.count = 0
        if self.lsb_first:
            self.shift = (self.shift >> 1) | (sample << 7)
        else:
            self.shift = (self.shift << 1) | sample
        self.count += 1
        if self.count < 8:
            return None

        byte = self.shift
        self.shift = self.count = 0
        mismatch = None
        if self.automatic or compare:
            mismatch = bool((byte ^ self.expected) & self.mask)
        return Reception(byte, mismatch)
