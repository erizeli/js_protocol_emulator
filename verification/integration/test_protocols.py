"""Exercise encoded programs against pin-level peers and check recorded evidence."""
import unittest

from integration.protocols import i2c, spi, uart
from model.assertions import Failure


def transitions(trace):
    previous = trace.base_value
    for t, event in trace.timeline():
        yield t, previous, event.pin_value
        previous = event.pin_value


class ProtocolTests(unittest.TestCase):
    def clean(self, run):
        self.assertEqual(run.failures, [])
        self.assertEqual(run.triggers, [])
        self.assertIsNone(run.trace.failure)
        self.assertTrue(run.trace.frozen)
        self.assertEqual(run.trace.freeze_cycle, run.halt_cycle)
        self.assertEqual([byte for _, byte in run.received], [0x53])

    def fault(self, run, slot, t, reason="extra event"):
        expected = Failure(t, slot, reason)
        self.assertEqual(run.failures, [expected])
        self.assertEqual(run.triggers, [t])
        self.assertEqual(run.trace.failure, expected)
        self.assertTrue(run.trace.frozen)

    def test_uart_request_and_reply(self):
        run = uart()
        self.clean(run)
        # Decode both 8N1 frames independently at their bit centers.
        for pin, start in [(0, 436), (1, 5210)]:
            changes = [(t, new >> pin & 1) for t, old, new in transitions(run.trace)
                       if (old ^ new) & (1 << pin)]
            self.assertEqual(changes[0], (start, 0))
            self.assertTrue(all((t - start) % 434 == 0 for t, _ in changes))
            frame = [next(v for t, v in reversed(changes) if t <= start + 217 + 434*i)
                     for i in range(10)]
            self.assertEqual(frame, [0, 1, 1, 0, 0, 1, 0, 1, 0, 1])

    def test_uart_corrupt_data(self):
        run = uart(reply=0x43)
        self.assertEqual(run.received, [(8899, 0x43)])
        self.fault(run, 1, 8899)

    def test_uart_missing_stop(self):
        run = uart(bad_stop=True)
        self.assertEqual(run.received, [(8899, 0x53)])
        self.fault(run, 2, 9335)
        self.assertEqual(run.trace.events[-1].pin_value, 3)

    def test_uart_silent_peer(self):
        run = uart(reply=None)
        self.fault(run, 0, 5643, "timeout")
        self.assertEqual(run.received, [])
        self.assertEqual(run.halt_cycle, 5643)
        self.assertEqual(run.trace.freeze_cycle, 5643 + 868)

    def test_spi_mode_zero(self):
        run = spi()
        self.clean(run)
        rising = [(t, new) for t, old, new in transitions(run.trace)
                  if not old & 2 and new & 2 and not new & 4]
        self.assertEqual([t for t, _ in rising], list(range(52, 403, 50)))
        for pin in (0, 3):
            self.assertEqual([value >> pin & 1 for _, value in rising],
                             [0, 1, 0, 1, 0, 0, 1, 1])
        self.assertEqual(run.trace.events[-1].pin_value & 6, 4)

    def test_spi_extra_clock_even_with_correct_data(self):
        run = spi(extra_clock=True)
        self.assertEqual(run.received, [(413, 0x53)])
        self.fault(run, 0, 452)
        self.assertEqual(run.trace.freeze_reason, "events")
        self.assertEqual([t for t, _ in run.trace.timeline()][-3:], [452, 477, 502])

    def test_spi_corrupt_miso(self):
        run = spi(reply=0x52)
        self.fault(run, 1, 413)
        self.assertEqual(run.received, [(413, 0x52)])

    def test_spi_delayed_miso_sweep(self):
        # Launch is visible to the peer one tick after the clock output changes.
        # 1 + 32 cycles of delay minus 25 low cycles gives offset 8.
        for offset in range(25):
            with self.subTest(offset=offset):
                run = spi(delay=32, sample_offset=offset)
                if offset < 8:
                    self.fault(run, 1, 401 + offset)
                    self.assertEqual(run.received, [(401 + offset, 0x29)])
                else:
                    self.clean(run)

    def test_i2c_read_address_ack_data_nack_stop(self):
        run = i2c()
        self.clean(run)
        waveform = list(transitions(run.trace))
        self.assertEqual(waveform[0][1:], (3, 2))
        self.assertEqual(waveform[-1][1:], (2, 3))
        rising = [new & 1 for _, old, new in waveform if not old & 2 and new & 2]
        # Address 0x50 + read, ACK, data 0x53, controller NACK, STOP setup.
        self.assertEqual(rising, [int(b) for b in "10100001" "0" "01010011" "1" "0"])
        self.assertFalse(any(old & new & 2 and (old ^ new) & 1
                             for _, old, new in waveform[1:-1]))

    def test_i2c_address_nack(self):
        run = i2c(nack=True)
        self.fault(run, 1, 4645)
        self.assertEqual(run.received, [])
        self.assertEqual(run.halt_cycle, 5520)
        self.assertEqual(run.halt_pins, 3)  # Both lines released after STOP.
        self.assertIn((4517, 3), [(t, e.pin_value) for t, e in run.trace.timeline()])

    def test_i2c_corrupt_reply(self):
        run = i2c(reply=0x43)
        self.assertEqual(run.received, [(8659, 0x43)])
        self.fault(run, 2, 8659)

    def test_i2c_clock_stretch_boundary(self):
        # MARK precedes the observed rising edge by two cycles without stretch.
        for stretch in (1, 30, 98):
            run = i2c(stretch=stretch)
            self.clean(run)
            self.assertEqual(run.received, [(8659 + stretch, 0x53)])
        self.fault(i2c(stretch=99), 0, 5117, "timeout")

    def test_i2c_stuck_clock(self):
        run = i2c(stretch=None)
        self.fault(run, 0, 5117, "timeout")
        self.assertEqual(run.halt_cycle, 5117)
        self.assertEqual(run.received, [])
        self.assertEqual(run.trace.freeze_reason, "timeout")
        self.assertFalse(run.trace.events[-1].pin_value & 2)
