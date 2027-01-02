"""Host register encoding and chronological readback for the Tiny Tapeout RTL."""
from .assertions import Balance, Count, Deadline
from .instructions import check

WRITE, LOAD, READ, TRACE = 1, 2, 0x81, 0x82
CONTROL = 255
START, RESTART, STOP, FREEZE = 1, 2, 3, 4
STATUS, PC, RX, HISTORY, NEWEST, FAILURE, TIMES = range(0x80, 0x87)


def source(event):
    if event is None:
        return 0
    kind = {"pattern": 1, "marker": 2, "byte": 3, "mismatch": 4}[event.kind]
    return kind << 26 | event.mask << 13 | event.value


def descriptor(rule):
    action = int(rule.halt) << 26
    if isinstance(rule, Deadline):
        action |= int(rule.overlap == "ignore") << 27
        return (action | 1 << 24 | rule.cycles, source(rule.request), source(rule.response), 0)
    if isinstance(rule, Count):
        return (action | 2 << 24 | rule.expected, source(rule.event), 0, source(rule.end))
    if isinstance(rule, Balance):
        return (action | 3 << 24, source(rule.request), source(rule.response), source(rule.end))
    raise ValueError("unknown rule")


def readback(memory, oldest, count, newest):
    """Return (40-bit timestamp, raw replay word) pairs, oldest first."""
    check("oldest", oldest, 255)
    check("count", count, 256)
    check("newest", newest, (1 << 40) - 1)
    timeline = []
    for i in reversed(range(count)):
        word = memory[(oldest + i) % 256]
        timeline.append((newest, word))
        newest = (newest - (word >> 16)) % (1 << 40)
    return timeline[::-1]
