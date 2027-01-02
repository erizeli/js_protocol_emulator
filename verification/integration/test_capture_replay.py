"""Trace reconstruction from physical SRAM order, including timestamp wrap."""
import unittest
from model.host import readback


class ReadbackTests(unittest.TestCase):
    def test_wrapped_addresses_and_time(self):
        memory = [0]*256
        memory[254], memory[255], memory[0] = 0x00010101, 0x00030100, 0x00020101
        entries = readback(memory, 254, 3, 1)
        self.assertEqual([t for t, _ in entries], [(1 << 40)-4, (1 << 40)-1, 1])
        self.assertEqual([word for _, word in entries], [memory[254], memory[255], memory[0]])

    def test_empty_history(self):
        self.assertEqual(readback([], 0, 0, 0), [])
