"""Bounded 50 MHz protocol experiments with digital peer devices."""
from dataclasses import dataclass, field

from model.assertions import AssertionEngine, Count, Deadline, Event
from model.executor import Executor
from model.instructions import Instruction as I, Op, check
from model.pins import Drive, PinModel
from model.receiver import Receiver
from model.trace import TraceCapture


@dataclass
class Run:
    trace: TraceCapture
    received: list = field(default_factory=list)
    failures: list = field(default_factory=list)
    triggers: list = field(default_factory=list)
    halt_cycle: int = None
    halt_pins: int = None


def _run(program, peer, rules, channels, *, slot, pullups, limit, lsb=False,
         hold_last=False, post_timeout=100):
    trace = TraceCapture(channels, post_events=2, timeout=post_timeout)
    cpu = Executor([ins.encode() for ins in program], slots=[slot], hold_last=hold_last,
                   receiver=Receiver(expected=0x53, lsb_first=lsb),
                   monitor=AssertionEngine(*rules), trace=trace)
    bus = PinModel(cpu, pullups=pullups)
    run = Run(trace)
    last = None
    for t in range(limit):
        edge = bus.step(peer(t, last))
        if edge.before.contention or edge.after.contention:
            raise AssertionError(f"bus contention at cycle {t}")
        last = edge.after.high
        cycle = edge.cycle
        if cycle.reception is not None:
            run.received.append((t, cycle.reception.byte))
        run.failures.extend(cycle.assertions.failures)
        if cycle.assertions.trigger:
            run.triggers.append(t)
        if cycle.halted:
            if run.halt_cycle is None:
                run.halt_cycle = t
                run.halt_pins = last
            if trace.failure is None or trace.frozen:
                return run
    raise TimeoutError(f"simulation exceeded {limit} cycles at PC {cpu.pc}")


def _bits(value):
    check("byte", value, 255)
    return [int(bit) for bit in f"{value:08b}"]


def _mismatch():
    return Count(Event("mismatch"), 0)


def uart(*, reply=0x53, bad_stop=False, runner=_run):
    """8N1 at 115200 baud. TX=0, RX=1. A silent peer uses reply=None."""
    period = 434
    program = [I(Op.DRIVE, mask=1, value=1), I(Op.OE, mask=1, value=1, hold=period)]
    for bit in [0] + _bits(0x53)[::-1] + [1]:
        program.append(I(Op.DRIVE, mask=1, value=bit, hold=period))
    program += [I(Op.MARK, marker=1), I(Op.WAIT, source=1, level=0),
                I(Op.DRIVE, hold=period + period // 2 - 1)]
    # Split each 434-cycle bit because DRIVE_SAMPLE holds at most 256 cycles.
    for _ in range(8):
        program += [I(Op.DRIVE_SAMPLE), I(Op.DRIVE, hold=period - 1)]
    program += [I(Op.BRANCH, source=1, level=1, target=len(program) + 2),
                I(Op.MARK, marker=2), I(Op.HALT)]
    rules = [Deadline(Event("marker", 1), Event.falling(1), 2 * period, halt=True),
             _mismatch(), Count(Event("marker", 2), 0)]
    start = None
    frame = [] if reply is None else [0] + _bits(reply)[::-1] + [int(not bad_stop)]

    def peer(t, last):
        nonlocal start
        if start is None and last is not None and not last & 1:
            start = t + 11 * period  # One idle bit after the transmitted frame.
        if start is None or t < start or t >= start + len(frame) * period:
            return Drive(2, 2)
        return Drive(2, frame[(t - start) // period] << 1)

    return runner(program, peer, rules, [0, 1], slot=(1, 0), pullups=1, limit=12000,
                lsb=True, hold_last=True, post_timeout=2 * period)


def spi(*, reply=0x53, extra_clock=False, sample_offset=12, delay=0, runner=_run):
    """Mode 0, 1 MHz. MOSI=0, SCLK=1, CS_n=2, MISO=3."""
    check("delay", delay, 49)
    program = [I(Op.DRIVE, mask=7, value=4), I(Op.OE, mask=7, value=7, hold=25)]
    for bit in _bits(0x53):
        program += [I(Op.DRIVE, mask=7, value=bit, hold=25),
                    I(Op.DRIVE_SAMPLE, mask=2, value=2, hold=25)]
    if extra_clock:
        program += [I(Op.DRIVE, mask=2, hold=25), I(Op.DRIVE, mask=2, value=2, hold=25)]
    program += [I(Op.DRIVE, mask=2, hold=25), I(Op.DRIVE, mask=4, value=4, hold=25),
                I(Op.HALT)]
    rules = [Count(Event("pattern", value=2, mask=6), 8, end=Event.rising(2)), _mismatch()]
    previous = 4
    bits = _bits(reply)
    index = -1
    level = 0
    update = None

    def peer(t, last):
        nonlocal previous, index, level, update
        # Select or falling SCLK launches the next reply bit after a delay.
        if last is not None:
            if not last & 4 and (previous & 4 or (previous & 2 and not last & 2)):
                index += 1
                update = t + delay
            previous = last
        if t == update:
            level = bits[index] if index < 8 else 0
        return Drive(8, level << 3)

    return runner(program, peer, rules, range(4), slot=(3, sample_offset), pullups=7,
                hold_last=True, limit=700)


def i2c(*, reply=0x53, nack=False, stretch=0, runner=_run):
    """Read one byte from address 0x50. SDA=0, SCL=1. None holds SCL low."""
    if stretch is not None and (not isinstance(stretch, int) or stretch < 0):
        raise ValueError("stretch must be a nonnegative cycle count or None")
    # Both latches stay low. Enable a driver to pull low, disable to release.
    program = [I(Op.OE, mask=1, value=1, hold=250)]  # START

    def clock(release):
        program.extend([I(Op.OE, mask=2, value=2, hold=5),
                        I(Op.OE, mask=1, value=int(not release), hold=244),
                        I(Op.MARK, marker=1), I(Op.OE, mask=2),
                        I(Op.WAIT, source=1, level=1)])

    for bit in _bits(0xA1):
        clock(bit)
        program.append(I(Op.DRIVE, hold=250))
    clock(True)  # Address ACK
    program.append(I(Op.DRIVE, hold=125))
    branch = len(program)
    program += [I(Op.BRANCH), I(Op.DRIVE, hold=123)]
    for _ in range(8):
        clock(True)
        program.append(I(Op.DRIVE_SAMPLE, hold=250))
    clock(True)  # Controller NACK ends the read.
    program.append(I(Op.DRIVE, hold=250))
    stop = len(program)
    clock(False)
    program += [I(Op.DRIVE, hold=250), I(Op.OE, mask=1, hold=250), I(Op.HALT)]
    program[branch] = I(Op.BRANCH, source=0, level=1, target=len(program))
    program += [I(Op.MARK, marker=2), I(Op.DRIVE, hold=120), I(Op.JUMP, target=stop)]
    rules = [Deadline(Event("marker", 1), Event.rising(1), 100, halt=True),
             Count(Event("marker", 2), 0), _mismatch()]
    bits = _bits(reply)
    previous = 3
    pulse = 0
    release_at = None

    def peer(t, last):
        nonlocal previous, pulse, release_at
        if last is not None:
            if previous & 2 and not last & 2:
                pulse += 1
                if pulse == 10 and stretch is not None:
                    release_at = t + 250 + stretch
            previous = last
        low = 0
        if not nack:
            if pulse == 9 or (10 <= pulse <= 17 and bits[pulse - 10] == 0):
                low |= 1
            if pulse == 10 and (release_at is None or t < release_at):
                low |= 2
        return Drive(low)

    return runner(program, peer, rules, [0, 1], slot=(0, 125), pullups=3, limit=11500,
                post_timeout=800)
