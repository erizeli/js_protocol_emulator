"""Assertion boundaries, simultaneous events and live protocol execution."""
import unittest

from model.assertions import AssertionEngine, Balance, Count, Deadline, Event, Failure
from model.executor import Executor
from model.instructions import Instruction, Op
from model.pins import Drive, PinModel
from model.receiver import Receiver


REQUEST = Event("marker", 0)
END = Event("marker", 1)
BYTE = Event("byte")
BAD = Event("mismatch")


class AssertionTests(unittest.TestCase):
    def test_inclusive_deadline_and_late_response(self):
        for delay in range(12):
            engine = AssertionEngine(Deadline(REQUEST, BYTE, 10))
            reports = [engine.step(marker=0 if t == 0 else None, byte=t == delay)
                       for t in range(13)]
            failures = [f for report in reports for f in report.failures]
            self.assertEqual(failures, [] if delay <= 10 else [Failure(10, 0, "timeout")])

    def test_overlap_never_extends_deadline(self):
        for policy in ("ignore", "fail"):
            engine = AssertionEngine(Deadline(REQUEST, BYTE, 2, overlap=policy))
            engine.step(marker=0)
            overlap = engine.step(marker=0)
            self.assertEqual(overlap.trigger, policy == "fail")
            if overlap.trigger:
                self.assertEqual(overlap.first.reason, "overlap")
            self.assertEqual(engine.step().failures, (Failure(2, 0, "timeout"),))
            self.assertFalse(engine.step().failures)

    def test_response_and_new_request_same_cycle(self):
        engine = AssertionEngine(Deadline(REQUEST, BYTE, 1))
        engine.step(marker=0)
        self.assertFalse(engine.step(marker=0, byte=True).failures)
        self.assertEqual(engine.step().first, Failure(2, 0, "timeout"))

    def test_count_includes_final_edge_and_rearms(self):
        engine = AssertionEngine(Count(BYTE, 2, end=END))
        engine.step(byte=True)
        self.assertFalse(engine.step(byte=True, marker=1).failures)
        self.assertEqual(engine.step(marker=1).first, Failure(2, 0, "missing event"))
        engine.step(byte=True)
        engine.step(byte=True)
        self.assertEqual(engine.step(byte=True).failures, (Failure(5, 0, "extra event"),))
        self.assertFalse(engine.step(marker=1).failures)

    def test_balance_never_banks_unexpected_responses(self):
        engine = AssertionEngine(Balance(REQUEST, BYTE, end=END))
        self.assertEqual(engine.step(byte=True).first.reason, "extra response")
        engine.step(marker=0)
        engine.step(marker=0)
        self.assertEqual(engine.step(marker=1, byte=True).failures,
                         (Failure(3, 0, "missing response"),))
        self.assertFalse(engine.step(marker=0, byte=True).failures)
        self.assertFalse(engine.step(marker=1).failures)

    def test_edges_patterns_and_unknowns(self):
        engine = AssertionEngine(Count(Event.rising(12), 0), Count(Event.falling(12), 0),
                                 Count(Event("pattern", value=5, mask=7), 0))
        samples = [(0, 0), (4101, 0), (4101, 0), (5, 0), (0, 4096), (4096, 0), (4101, 0)]
        hits = [[f.slot for f in engine.step(pins, unknown=unknown).failures]
                for pins, unknown in samples]
        self.assertEqual(hits, [[], [0, 2], [], [1], [], [], [2]])

    def test_simultaneous_and_later_failures(self):
        engine = AssertionEngine(Count(BYTE, 0), Balance(REQUEST, BYTE, halt=True),
                                 Count(BAD, 0), Count(Event.rising(0), 0))
        engine.step()
        report = engine.step(1, byte=True, mismatch=True)
        self.assertEqual([f.slot for f in report.failures], [0, 1, 2, 3])
        self.assertTrue(report.trigger and report.halt)
        later = engine.step(byte=True)
        self.assertEqual(later.first, Failure(1, 0, "extra event"))
        self.assertFalse(later.trigger)
        self.assertTrue(later.halt)

    def test_reset_clears_history_pending_counts_and_first_failure(self):
        engine = AssertionEngine(Deadline(REQUEST, BYTE, 1), Count(REQUEST, 1),
                                 Count(Event.falling(0), 0), Count(BAD, 0))
        engine.step(1, marker=0, mismatch=True)
        engine.reset()
        self.assertIsNone(engine.step(marker=0).first)
        self.assertEqual(engine.step().first, Failure(1, 0, "timeout"))

    def test_invalid_configuration(self):
        for build in [lambda: AssertionEngine(*([Count(BYTE, 0)] * 5)),
                      lambda: Deadline(REQUEST, BYTE, 0),
                      lambda: Deadline(REQUEST, BYTE, 2, overlap="restart"),
                      lambda: Count(BYTE, -1), lambda: Event.rising(13),
                      lambda: Event("pattern", value=2, mask=1),
                      lambda: AssertionEngine(Count(None, 2))]:
            with self.assertRaises(ValueError):
                build()


class LiveMonitorTests(unittest.TestCase):
    def test_extra_word_while_waiting_and_deadline_after_halt(self):
        word = Event.rising(1)
        monitor = AssertionEngine(Count(word, 1, halt=True), Deadline(REQUEST, END, 5))
        cpu = Executor([0xC0000000, 0x61000000, 0], monitor=monitor)
        bus = PinModel(cpu)
        edges = [bus.step(Drive(3, value)).cycle for value in (0, 2, 0, 2, 0, 2)]
        self.assertEqual([e.pc for e in edges], [0, 1, 1, 1, 1, 1])
        self.assertEqual([e.halted for e in edges], [False]*3 + [True]*3)
        self.assertEqual([e.index for e in edges if e.assertions.trigger], [3])
        self.assertEqual(edges[5].assertions.first, Failure(3, 0, "extra event"))
        self.assertIn(Failure(5, 1, "timeout"), edges[5].assertions.failures)

    def test_halt_outputs_and_no_repeated_marker(self):
        for hold in (False, True):
            monitor = AssertionEngine(Count(REQUEST, 0, halt=True))
            cpu = Executor([0x40101000, 0x30101000, 0xC0000000, 0], idle=2,
                           hold_last=hold, monitor=monitor)
            cpu.step()
            cpu.step()
            end = cpu.step()
            self.assertTrue(end.halted)
            self.assertEqual((end.enables, end.stimulus), (1, 3) if hold else (0, 2))
            self.assertFalse(cpu.step().assertions.failures)

    def test_receiver_mismatch_triggers_once_and_program_continues(self):
        monitor = AssertionEngine(Count(BAD, 0), Count(BYTE, 1, end=END))
        words = [Instruction(Op.DRIVE_SAMPLE).encode()] * 8 + [0xC0000001, 0]
        cpu = Executor(words, slots=[(0, 0)], receiver=Receiver(expected=0x53), monitor=monitor)
        edges = [cpu.step(int(bit)) for bit in "01000011"]
        self.assertEqual(edges[-1].assertions.first, Failure(7, 0, "extra event"))
        self.assertFalse(edges[-1].halted)
        self.assertFalse(cpu.step().assertions.failures)
        self.assertTrue(cpu.step().halted)
