"""Receive register tests and complete pin-to-branch paths."""
import unittest

from model.executor import Executor
from model.instructions import Instruction, Op, RESULT
from model.pins import Drive, PinModel
from model.receiver import Receiver, Reception


def bits(byte):
    return [int(bit) for bit in f"{byte:08b}"]


def sample_byte(compare=False):
    sample = Instruction(Op.DRIVE_SAMPLE)
    return [sample.encode()] * 7 + [Instruction(Op.DRIVE_SAMPLE, compare=compare).encode()]


class ReceiverTests(unittest.TestCase):
    def test_all_bytes_both_orders(self):
        for lsb_first in (False, True):
            rx = Receiver(expected=0x53, lsb_first=lsb_first)
            for byte in range(256):
                stream = bits(byte)
                if lsb_first:
                    stream.reverse()
                for bit in stream[:-1]:
                    self.assertIsNone(rx.step(bit))
                self.assertEqual(rx.step(stream[-1]), Reception(byte, byte != 0x53))

    def test_every_mask(self):
        for mask in range(256):
            rx = Receiver(expected=0x50, mask=mask)
            for byte in (0, 0x50, 0x53, 0x5F, 0x43, 0xFF):
                result = [rx.step(bit) for bit in bits(byte)][-1]
                self.assertEqual(result.mismatch, (byte & mask) != (0x50 & mask))

    def test_explicit_uses_only_final_flag_and_includes_final_bit(self):
        rx = Receiver(expected=1, automatic=False)
        for flag in (False, True):
            for _ in range(7):
                self.assertIsNone(rx.step(0, compare=True))
                self.assertIsNone(rx.step())
            self.assertEqual(rx.step(1, compare=flag), Reception(1, False if flag else None))

    def test_invalid_inputs_do_not_consume_sample(self):
        for kw in [dict(expected=-1), dict(expected=0, mask=256),
                   dict(expected=256), dict(expected=1, lsb_first=2)]:
            with self.assertRaises(ValueError):
                Receiver(**kw)
        rx = Receiver(expected=0)
        with self.assertRaises(ValueError):
            rx.step(2)
        self.assertEqual(rx.count, 0)


class ReceiverIntegrationTests(unittest.TestCase):
    def test_spi_offset_and_event_timing(self):
        # MISO is only driven on the programmed sample edge of each high phase.
        words = [0xE0202018] * 7 + [0xE0202118, 0]
        cpu = Executor(words, slots=[(3, 12)], receiver=Receiver(expected=0x53, automatic=False))
        bus = PinModel(cpu)
        trace = []
        for bit in bits(0x52):
            for offset in range(25):
                driver = Drive(8, bit << 3) if offset == 12 else Drive()
                trace.append(bus.step(driver).cycle)
        self.assertEqual([e.index for e in trace if e.mismatch_event], [187])
        self.assertEqual([e.reception for e in trace if e.reception], [Reception(0x52, True)])
        self.assertTrue(cpu.mismatch)
        self.assertTrue(bus.step().cycle.halted)

    def test_spi_full_duplex(self):
        # Send 0x53 and simultaneously receive 0x5F, checking the upper nibble.
        words = [Instruction(Op.DRIVE, mask=7, value=4).encode(),
                 Instruction(Op.OE, mask=7, value=7, hold=25).encode()]
        for bit in bits(0x53):
            words.append(Instruction(Op.DRIVE, mask=7, value=bit, hold=25).encode())
            words.append(0xE0202018)
        words += [Instruction(Op.DRIVE, mask=2, hold=25).encode(),
                  Instruction(Op.DRIVE, mask=4, value=4, hold=25).encode(), 0]
        bus = PinModel(Executor(words, slots=[(3, 12)], hold_last=True,
                                receiver=Receiver(expected=0x50, mask=0xF0)))
        for _ in range(26):
            bus.step()
        for tx, rx in zip(bits(0x53), bits(0x5F)):
            for t in range(50):
                edge = bus.step(Drive(8, rx << 3))
                self.assertEqual(edge.after.contention, 0)
                self.assertEqual(edge.after.high & 7, tx | (2 if t >= 25 else 0))
                self.assertEqual(edge.cycle.sample, rx if t == 37 else None)
                if edge.cycle.index == 413:
                    self.assertEqual(edge.cycle.reception, Reception(0x5F, False))
                else:
                    self.assertIsNone(edge.cycle.reception)
        for _ in range(50):
            bus.step()
        end = bus.step()
        self.assertTrue(end.cycle.halted)
        self.assertEqual(end.after.high & 6, 4)
        self.assertIs(bus.executor.mismatch, False)

    def test_failed_then_skipped_then_passed(self):
        # A failed comparison must survive a skipped byte and a taken branch.
        branch = Instruction(Op.BRANCH, source=RESULT, level=1, target=18).encode()
        words = sample_byte(True) + sample_byte() + [branch, 0] + sample_byte(True)
        words += [Instruction(Op.BRANCH, source=RESULT, level=1, target=0).encode(), 0]
        cpu = Executor(words, slots=[(0, 0)], receiver=Receiver(expected=0x53, automatic=False))
        trace = [cpu.step(bit) for bit in bits(0x43) + bits(0x53)]
        self.assertEqual(trace[-1].reception, Reception(0x53, None))
        self.assertTrue(cpu.mismatch)
        trace.extend([cpu.step(), cpu.step()])
        self.assertEqual(cpu.pc, 18)
        trace.extend(cpu.step(bit) for bit in bits(0x53))
        self.assertEqual(trace[-1].reception, Reception(0x53, False))
        self.assertFalse(cpu.mismatch)
        trace.extend([cpu.step(), cpu.step(), cpu.step()])
        self.assertTrue(trace[-1].halted)
        self.assertEqual([e.index for e in trace if e.mismatch_event], [7])

    def test_automatic_repeated_failures_and_partial_halt(self):
        words = sample_byte() * 2 + sample_byte()[:7] + [0]
        cpu = Executor(words, slots=[(0, 0)], receiver=Receiver(expected=0x53, lsb_first=True))
        trace = [cpu.step(bit) for bit in (bits(0x52)[::-1] * 3)[:23]]
        trace.append(cpu.step())
        self.assertEqual([e.index for e in trace if e.mismatch_event], [7, 15])
        self.assertEqual([e.reception.byte for e in trace if e.reception], [0x52, 0x52])

    def test_clear_rx_starts_new_byte_and_preserves_result(self):
        clear = Instruction(Op.DRIVE_SAMPLE, clear_rx=True, hold=3).encode()
        words = sample_byte() + sample_byte()[:5] + [clear] + sample_byte()[:7] + [0]
        cpu = Executor(words, slots=[(0, 0)], receiver=Receiver(expected=0x53))
        for bit in bits(0x43) + [1]*5:
            cpu.step(bit)
        for bit in [0, 1, 1]:  # Only the first edge samples during the hold.
            self.assertIsNone(cpu.step(bit).reception)
        self.assertTrue(cpu.mismatch)
        self.assertEqual(cpu.receiver.count, 1)
        for bit in bits(0x53)[1:]:
            edge = cpu.step(bit)
        self.assertEqual(edge.reception, Reception(0x53, False))

    def test_no_result_before_first_check(self):
        branch = Instruction(Op.BRANCH, source=RESULT, level=0).encode()
        cpu = Executor(sample_byte() + [branch], slots=[(0, 0)],
                       receiver=Receiver(expected=0, automatic=False))
        with self.assertRaises(ValueError):
            cpu.step(mismatch=False)
        for _ in range(8):
            cpu.step()
        self.assertIsNone(cpu.mismatch)
        with self.assertRaises(RuntimeError):
            cpu.step()
