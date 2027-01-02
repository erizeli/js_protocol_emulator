"""Compare independent slot activity, primary failure and halts with Python."""
import random
import cocotb
from cocotb.triggers import Timer
from model.assertions import AssertionEngine, Deadline, Count, Balance, Event
from model.host import descriptor
from rtl_clock import edge


async def exercise(d, rules, samples, width=24):
    ref = AssertionEngine(*rules, width=width)
    d.clk.value = d.rst_n.value = d.start.value = d.tick.value = 0
    d.rules.value = sum(word << (128*i + 32*j) for i, rule in enumerate(rules)
                        for j, word in enumerate(descriptor(rule)))
    await edge(d)
    d.rst_n.value = d.tick.value = 1
    reasons = ["", "timeout", "overlap", "extra event", "missing event",
               "extra response", "missing response", "overflow"]
    for t, (pins, marker, byte, bad) in enumerate(samples):
        d.timestamp.value = t
        d.pins.value = pins
        d.marker_valid.value = marker is not None
        d.marker_id.value = marker or 0
        d.byte_valid.value = byte
        d.mismatch_event.value = bad
        report = ref.step(pins, marker=marker, byte=byte, mismatch=bad)
        await Timer(1, unit="ns")
        assert int(d.failures.value) == sum(1 << f.slot for f in report.failures), t
        assert int(d.halt.value) == report.halt, t
        assert int(d.trigger.value) == report.trigger, t
        await edge(d)
        assert int(d.overflow.value) == sum(int(x) << i for i, x in enumerate(ref.locked))
        assert int(d.first_mask.value) == ref.first_mask
        if report.first is not None:
            assert int(d.first_slot.value) == report.first.slot
            assert int(d.first_time.value) == report.first.cycle
            assert reasons[int(d.first_reason.value)] == report.first.reason
    d.start.value = 1
    await edge(d)
    assert not int(d.first_mask.value) and not int(d.overflow.value)


@cocotb.test()
async def randomized_four_slots(d):
    rng = random.Random(2027)
    for overlap in ("ignore", "fail"):
        rules = [Deadline(Event.rising(12), Event("byte"), 7, overlap, True),
                 Count(Event("mismatch"), 2, Event("marker", 0)),
                 Balance(Event("marker", 1), Event.falling(2), Event("marker", 0), True),
                 Count(Event("pattern", 5, 7), 0)]
        samples = [(rng.randrange(8192), rng.choice([None, None, 0, 1]),
                    rng.randrange(8) == 0, rng.randrange(3) == 0) for _ in range(1200)]
        await exercise(d, rules, samples)


@cocotb.test()
async def simultaneous_and_deadline_boundary(d):
    rules = [Deadline(Event("marker", 2), Event("byte"), 2),
             Count(Event("byte"), 0), Count(Event("byte"), 0, halt=True),
             Balance(Event("marker", 0), Event("byte"))]
    await exercise(d, rules, [(0, 2, 0, 0), (0, None, 0, 0), (0, None, 1, 0),
                              (0, 2, 0, 0), (0, None, 0, 0), (0, None, 0, 0)])
