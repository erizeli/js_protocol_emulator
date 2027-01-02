"""Trace readback, circular history and assertion-triggered capture."""
import random
import unittest

from model.assertions import AssertionEngine, Count, Deadline, Event as Source, Failure
from model.events import Event, capture_events
from model.executor import Executor
from model.pins import Drive, PinModel
from model.receiver import Receiver
from model.trace import TraceCapture


class TraceTests(unittest.TestCase):
    def test_channel_order_and_simultaneous_changes(self):
        trace = TraceCapture([12, 0, 8], post_events=1, timeout=8)
        trace.step(1)
        trace.step(3)  # Pin 1 is unselected.
        trace.step(0x1100)
        self.assertEqual(trace.base_value, 2)
        self.assertEqual(trace.events, (Event(2, 7, 5),))
        self.assertEqual(trace.words, (0x00020705,))

    def test_random_history_matches_unbounded_reference_after_wraps(self):
        rng = random.Random(2027)
        trace = TraceCapture(range(8), post_events=12, timeout=100)
        values = [0xAB]
        for _ in range(2400):
            values.append(rng.randrange(256) if rng.randrange(2) else values[-1])
        for value in values:
            trace.step(value)
        reference = capture_events(values[0], values[1:])
        self.assertGreater(len(reference), 1024)
        self.assertEqual(trace.events, tuple(reference[-256:]))
        self.assertEqual(trace.base_cycle, sum(e.delta_time for e in reference[:-256]))
        self.assertEqual(trace.base_value, reference[-257].pin_value)
        expected = [(i, values[i]) for i in range(1, len(values)) if values[i] != values[i-1]]
        self.assertEqual([(i, e.pin_value) for i, e in trace.timeline()], expected[-256:])

    def test_exact_max_delta_change_uses_one_word(self):
        trace = TraceCapture([0], post_events=0, timeout=1)
        for _ in range(65535):
            trace.step(0)
        trace.step(1)
        self.assertEqual(trace.words, (0xFFFF0101,))

    def test_extension_finishes_post_capture_and_preserves_history(self):
        trace = TraceCapture([0], depth=3, post_events=2, timeout=140000)
        trace.step(0)
        trace.step(1)
        trace.step(0)
        trace.step(1, failure=Failure(3, 2, "error"))
        trace.step(0)
        for _ in range(65534):
            trace.step(0)
        self.assertFalse(trace.frozen)
        trace.step(0)
        self.assertEqual(trace.freeze_cycle, 65539)
        self.assertEqual(trace.freeze_reason, "events")
        self.assertEqual(trace.words, (0x00010101, 0x00010100, 0xFFFF0000))
        self.assertEqual(trace.base_cycle, 2)

    def test_trigger_edge_and_post_window(self):
        trace = TraceCapture([0], depth=4, post_events=2, timeout=10)
        failure = Failure(5, 0, "extra event")
        for i in range(6):
            trace.step(i % 2, failure=failure if i == 5 else None)
        trace.step(1)
        trace.step(0, failure=Failure(7, 1, "later"))
        self.assertFalse(trace.frozen)
        trace.step(1)
        trace.step(0)
        self.assertEqual(trace.failure, failure)
        self.assertEqual([i for i, _ in trace.timeline()], [4, 5, 7, 8])
        self.assertEqual((trace.freeze_cycle, trace.freeze_reason), (8, "events"))

    def test_trigger_on_baseline_and_rearm(self):
        trace = TraceCapture([0], post_events=0, timeout=1)
        trace.step(1, failure=Failure(0, 0, "error"))
        self.assertTrue(trace.frozen)
        self.assertEqual(trace.freeze_cycle, 0)
        self.assertEqual(trace.events, ())
        trace.reset()
        self.assertIsNone(trace.failure)
        trace.step(0)
        trace.step(1, failure=Failure(1, 1, "error"))
        self.assertEqual(trace.words, (0x00010101,))
        self.assertEqual(trace.freeze_cycle, 1)

    def test_timeout_edge_included_and_count_wins_tie(self):
        for target, reason in [(1, "events"), (2, "timeout")]:
            trace = TraceCapture([0], post_events=target, timeout=2)
            trace.step(0, failure=Failure(0, 0, "error"))
            trace.step(0)
            trace.step(1)
            self.assertEqual(trace.freeze_reason, reason)
            self.assertEqual(trace.events, (Event(2, 1, 1),))

    def test_invalid_configuration_and_timestamp(self):
        for pins in ([], [0, 0], [13], range(9)):
            with self.assertRaises(ValueError):
                TraceCapture(pins, post_events=0, timeout=1)
        for depth, target, timeout in [(257, 0, 1), (1, 2, 1), (1, 0, 0), (0, 0, 1)]:
            with self.assertRaises(ValueError):
                TraceCapture([0], depth=depth, post_events=target, timeout=timeout)
        trace = TraceCapture([0], post_events=0, timeout=1)
        with self.assertRaises(ValueError):
            trace.step(0, failure=Failure(2, 1, "late"))
        self.assertEqual(trace.cycle, 0)


class LiveTraceTests(unittest.TestCase):
    def test_deadline_on_silent_bus_then_timeout_after_halt(self):
        trace = TraceCapture([0], post_events=3, timeout=4)
        monitor = AssertionEngine(Deadline(Source("marker", 0), Source.rising(0), 2, halt=True))
        cpu = Executor([0xC0000000, 0x61000000, 0], monitor=monitor, trace=trace)
        for _ in range(6):
            cpu.step()
        self.assertTrue(cpu.halted)
        self.assertFalse(trace.frozen)
        cpu.step()
        self.assertEqual(trace.failure, Failure(2, 0, "timeout"))
        self.assertEqual((trace.freeze_cycle, trace.freeze_reason), (6, "timeout"))
        self.assertEqual(trace.events, ())

    def test_extra_word_and_post_halt_pin_activity(self):
        trace = TraceCapture([1], post_events=2, timeout=10)
        monitor = AssertionEngine(Count(Source.rising(1), 1, halt=True))
        bus = PinModel(Executor([0x61000000, 0], monitor=monitor, trace=trace))
        for value in [0, 2, 0, 2, 0, 2, 0]:
            bus.step(Drive(3, value))
        self.assertTrue(bus.executor.halted)
        self.assertEqual(trace.failure, Failure(3, 0, "extra event"))
        self.assertEqual(trace.freeze_cycle, 5)
        self.assertEqual([i for i, _ in trace.timeline()], [1, 2, 3, 4, 5])

    def test_receiver_mismatch_freezes_without_stopping_program(self):
        trace = TraceCapture([0], post_events=0, timeout=5)
        cpu = Executor([0xE0000000]*8 + [0], slots=[(0, 0)], receiver=Receiver(expected=0x53),
                       monitor=AssertionEngine(Count(Source("mismatch"), 0)), trace=trace)
        for bit in "01000011":
            cpu.step(int(bit))
        self.assertFalse(cpu.halted)
        self.assertEqual(trace.failure.cycle, 7)
        self.assertEqual(trace.freeze_cycle, 7)
        self.assertTrue(cpu.step().halted)
        self.assertEqual([i for i, _ in trace.timeline()], [1, 2, 6])

    def test_pre_edge_sampling_and_invalid_pin_retry(self):
        trace = TraceCapture([0], post_events=1, timeout=4)
        cpu = Executor([0x40101000, 0], trace=trace)
        bus = PinModel(cpu)
        with self.assertRaisesRegex(ValueError, "trace input"):
            bus.step()
        self.assertEqual((cpu.cycle, trace.cycle), (0, 0))
        bus = PinModel(cpu, pullups=1)
        bus.step()
        self.assertEqual(trace.base_value, 1)
        bus.step()
        self.assertEqual(trace.events, (Event(1, 1, 0),))
