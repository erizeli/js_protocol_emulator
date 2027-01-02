"""Digital bus and edge-ordering tests, independent of RTL."""
from itertools import product
import unittest

from model.executor import Executor
from model.instructions import Instruction, Op
from model.pins import Drive, PinModel, resolve


def setup_bus(*instructions, pullups=0, **options):
    words = [i.encode() for i in instructions] + [0]
    return PinModel(Executor(words, **options), pullups=pullups)


class ResolutionTests(unittest.TestCase):
    def test_every_single_line_combination(self):
        for chip, a, b, pull in product((None, 0, 1), (None, 0, 1), (None, 0, 1), (0, 1)):
            drivers = [Drive() if x is None else Drive(1, x) for x in (chip, a, b)]
            line = resolve(*drivers, pullups=pull)
            active = {chip, a, b} - {None}
            with self.subTest(chip=chip, a=a, b=b, pull=pull):
                self.assertEqual(line.high, active == {1} or (not active and pull))
                self.assertEqual(line.contention, len(active) == 2)
                self.assertEqual(line.floating & 1, not active and not pull)
                self.assertEqual(line.floating >> 1, 0xFFF)

    def test_independent_masks(self):
        # Bit 0 conflicts, bit 1 is low, bit 2 is pulled high, pin 12 is high.
        levels = resolve(Drive(3, 1), Drive(0x1001, 0x1000), pullups=7)
        self.assertEqual(levels.high, 0x1004)
        self.assertEqual(levels.contention, 1)
        self.assertEqual(levels.floating, 0xFF8)

    def test_illegal_drivers(self):
        for op in [lambda: Drive(-1), lambda: Drive(0, 8192),
                   lambda: resolve(Drive(256)), lambda: resolve(Drive(), pullups=8192)]:
            with self.assertRaises(ValueError):
                op()


class EdgeTests(unittest.TestCase):
    def test_preload_enable_and_halt(self):
        for hold in (False, True):
            bus = setup_bus(Instruction(Op.DRIVE, mask=1, value=1),
                            Instruction(Op.OE, mask=1, value=1), hold_last=hold)
            self.assertEqual(bus.step().after.floating & 1, 1)
            enabled = bus.step()
            self.assertEqual(enabled.before.floating & 1, 1)
            self.assertEqual(enabled.after.high, 1)
            end = bus.step()
            self.assertEqual(end.before, enabled.after)
            self.assertEqual(end.after.high, int(hold))
            self.assertEqual(end.after.floating & 1, int(not hold))

    def test_open_drain_clock_stretch(self):
        bus = setup_bus(Instruction(Op.OE, mask=2, value=2),
                        Instruction(Op.OE, mask=2, value=0),
                        Instruction(Op.WAIT, source=1, level=1), pullups=3)
        target_low = Drive(enables=2)
        self.assertEqual(bus.step().after.high, 1)
        self.assertEqual(bus.step(target_low).after.high, 1)
        self.assertEqual(bus.step(target_low).cycle.pc, 2)
        self.assertEqual(bus.step(target_low).cycle.pc, 2)
        released = bus.step()
        self.assertEqual(released.before.high, 3)
        self.assertEqual(released.cycle.pc, 2)
        self.assertTrue(bus.step().cycle.halted)

    def test_sample_sees_old_level_on_drive_edge(self):
        bus = setup_bus(Instruction(Op.OE, mask=1, value=1),
                        Instruction(Op.DRIVE_SAMPLE, mask=1, value=1),
                        Instruction(Op.DRIVE_SAMPLE), slots=[(0, 0)])
        bus.step()
        change = bus.step()
        self.assertEqual(change.cycle.sample, 0)
        self.assertEqual(change.after.high, 1)
        self.assertEqual(bus.step().cycle.sample, 1)

    def test_monitor_input_only_needed_on_sample_edge(self):
        bus = setup_bus(Instruction(Op.DRIVE_SAMPLE, hold=3), slots=[(12, 1)])
        self.assertIsNone(bus.step().cycle.sample)
        self.assertEqual(bus.step(Drive(4096, 4096)).cycle.sample, 1)
        self.assertIsNone(bus.step().cycle.sample)

    def test_contention_appears_after_enable_then_clears(self):
        bus = setup_bus(Instruction(Op.OE, mask=1, value=1),
                        Instruction(Op.WAIT, source=0, level=0))
        high = Drive(1, 1)
        edge = bus.step(high)
        self.assertEqual(edge.before.high, 1)
        self.assertEqual(edge.after.contention, 1)
        with self.assertRaisesRegex(ValueError, "pin 0"):
            bus.step(high)
        retry = bus.step()
        self.assertEqual(retry.cycle.index, 1)
        self.assertEqual(retry.before.contention, 0)
        self.assertTrue(bus.step().cycle.halted)

    def test_bad_sample_does_not_commit_drive_or_result(self):
        bus = setup_bus(Instruction(Op.DRIVE_SAMPLE, mask=1, value=1), slots=[(2, 0)])
        with self.assertRaisesRegex(ValueError, "pin 2"):
            bus.step(mismatch=True)
        self.assertEqual(bus.executor.outputs, 0)
        self.assertIsNone(bus.executor.mismatch)
        self.assertEqual(bus.step(Drive(4)).cycle.index, 0)

    def test_branch_reads_only_on_entry(self):
        bus = setup_bus(Instruction(Op.BRANCH, source=8, level=1, target=2),
                        Instruction(Op.MARK, marker=5))
        with self.assertRaisesRegex(ValueError, "pin 8"):
            bus.step()
        bus.step(Drive(256, 256))
        self.assertEqual(bus.step().cycle.pc, 0)
        self.assertTrue(bus.step().cycle.halted)
