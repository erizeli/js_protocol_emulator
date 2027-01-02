"""Run with make -C verification model. No simulator required."""
import random
import unittest

from model.executor import Executor
from model.instructions import Instruction, Op, RESULT, decode


class EncodingTests(unittest.TestCase):
    def test_known_words(self):
        vectors = [
            (Instruction(Op.HALT), 0),
            (Instruction(Op.DRIVE_SAMPLE, clear_rx=True), 0xE0000200),
            (Instruction(Op.DRIVE, mask=1, value=1, hold=434), 0x201011B1),
            (Instruction(Op.DRIVE, bank=1, mask=63, value=63, hold=4096), 0x33F3FFFF),
            (Instruction(Op.OE, mask=1, value=1, hold=434), 0x401011B1),
            (Instruction(Op.WAIT, source=12, level=1), 0x79000000),
            (Instruction(Op.BRANCH, source=RESULT, level=1, target=255), 0x9B0000FF),
            (Instruction(Op.JUMP, target=255), 0xA00000FF),
            (Instruction(Op.MARK, marker=23), 0xC0000017),
            (Instruction(Op.DRIVE_SAMPLE, mask=2, value=2, hold=25, compare=True),
             0xE0202118),
            (Instruction(Op.DRIVE_SAMPLE, slot=1, hold=250), 0xE00004F9),
        ]
        for ins, word in vectors:
            with self.subTest(ins=ins):
                self.assertEqual(ins.encode(), word)
                self.assertEqual(decode(word), ins)

    def test_illegal_words(self):
        for word in [-1, 1 << 32, 1, 0x34000000, 0x50000000, 0x7A000000,
                     0x60000001, 0x9C000000, 0xA0000100, 0xC0000100, 0xF4000200]:
            with self.subTest(word=word), self.assertRaises(ValueError):
                decode(word)

    def test_illegal_operands(self):
        for ins in [Instruction(Op.DRIVE, hold=0), Instruction(Op.OE, hold=4097),
                    Instruction(Op.HALT, marker=1), Instruction(Op.DRIVE_SAMPLE, hold=257),
                    Instruction(Op.DRIVE_SAMPLE, slot=4), Instruction(Op.JUMP, target=256)]:
            with self.subTest(ins=ins), self.assertRaises(ValueError):
                ins.encode()


class ExecutionTests(unittest.TestCase):
    def test_uart_entire_frame(self):
        low, high = 0x201001B1, 0x201011B1
        cpu = Executor([0x20101000, 0x401011B1, low, high, high, low, low,
                        high, low, high, low, high, 0], hold_last=True)
        self.assertEqual(cpu.step().enables, 0)
        # Idle, start, eight LSB-first data bits, stop.
        bits = [1, 0] + [(0x53 >> i) & 1 for i in range(8)] + [1]
        for address, bit in enumerate(bits, 1):
            for _ in range(434):
                edge = cpu.step()
                self.assertEqual((edge.pc, edge.enables, edge.outputs), (address, 1, bit))
        end = cpu.step()
        self.assertEqual((end.index, end.halted, end.enables, end.outputs), (4775, True, 1, 1))
        with self.assertRaises(StopIteration):
            cpu.step()

    def test_random_masked_updates(self):
        rng = random.Random(53)
        words = []
        expected = []
        banks = [0, 0, 0]
        for _ in range(255):
            reg = rng.randrange(3)
            mask, value = rng.randrange(256), rng.randrange(256)
            if reg == 2:
                mask &= 63
                value &= 63
            hold = rng.randint(1, 8)
            ins = Instruction(Op.OE if reg == 1 else Op.DRIVE, bank=int(reg == 2),
                              mask=mask, value=value, hold=hold)
            words.append(ins.encode())
            for bit in range(8):
                if mask & (1 << bit):
                    banks[reg] = (banks[reg] & ~(1 << bit)) | (value & (1 << bit))
            expected.extend([tuple(banks)] * hold)
        cpu = Executor(words + [0])
        for state in expected:
            edge = cpu.step()
            self.assertEqual((edge.outputs, edge.enables, edge.stimulus), state)
        self.assertTrue(cpu.step().halted)

    def test_halt_release_and_idle(self):
        cpu = Executor([0x4FFFF000, 0x33F00000, 0], idle=5)
        self.assertEqual(cpu.step().enables, 255)
        self.assertEqual(cpu.step().stimulus, 0)
        end = cpu.step()
        self.assertEqual((end.enables, end.stimulus), (0, 5))

    def test_wait_and_marker(self):
        cpu = Executor([0x79000000, 0x60000000, 0xC0000000, 0])
        edges = [cpu.step(pins) for pins in [0, 1, 4096, 0, 0, 0]]
        self.assertEqual([e.pc for e in edges], [0, 0, 0, 1, 2, 3])
        self.assertEqual([e.marker for e in edges], [None] * 4 + [0, None])

    def test_branch_samples_once_and_jump_takes_two_cycles(self):
        for first, target in [(0, 1), (1, 2)]:
            cpu = Executor([0x81000002, 0xA0000003, 0xA0000003, 0])
            pcs = [cpu.step(pin).pc for pin in [first, 1-first, 0, 0, 0]]
            self.assertEqual(pcs, [0, 0, target, target, 3])

    def test_branch_to_self_resamples(self):
        cpu = Executor([0x81000000, 0])
        self.assertEqual([cpu.step(p).pc for p in [1, 0, 0, 1, 0]], [0, 0, 0, 0, 1])

    def test_comparison_persists_until_replaced(self):
        cpu = Executor([0x9B000000, 0])
        with self.assertRaises(RuntimeError):
            cpu.step()
        self.assertEqual([cpu.step(mismatch=m).pc for m in [1, None, None, None, 0, None, None]],
                         [0, 0, 0, 0, 0, 0, 1])

    def test_spi_sample_pulse(self):
        cpu = Executor([0xE0202118, 0], slots=[(3, 12)])
        edges = [cpu.step(8 if t == 12 else 0) for t in range(25)]
        self.assertTrue(all(e.outputs == 2 for e in edges))
        self.assertEqual([e.sample for e in edges], [None]*12 + [1] + [None]*12)
        self.assertEqual([e.index for e in edges if e.compare], [12])
        self.assertTrue(cpu.step().halted)

    def test_sample_boundaries(self):
        cpu = Executor([0xE0000000, 0xE0000CFF, 0], slots=[(0, 0)]*3 + [(12, 255)])
        self.assertEqual(cpu.step().sample, 0)
        for _ in range(255):
            self.assertIsNone(cpu.step().sample)
        self.assertEqual(cpu.step(4096).sample, 1)
        self.assertTrue(cpu.step().halted)

    def test_invalid_programs(self):
        for words in [[], [0]*257, [0xA0000001], [0xE0000000]]:
            with self.assertRaises(ValueError):
                Executor(words)
        with self.assertRaises(ValueError):
            Executor([0xE0000000], slots=[(0, 1)])
        cpu = Executor([0x20000000])
        cpu.step()
        with self.assertRaises(RuntimeError):
            cpu.step()
