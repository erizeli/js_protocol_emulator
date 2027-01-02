"""Closed-loop instruction execution with real receiver feedback."""
import cocotb
from cocotb.triggers import Timer

from model.executor import Executor
from model.instructions import Instruction as I, Op, RESULT
from model.receiver import Receiver


async def run(d, program, stream, *, offset=0, lsb=False, auto=False, mask=255):
    words = [ins.encode() for ins in program]
    model = Executor(words, slots=[(0, offset)], receiver=Receiver(
        expected=0x53, mask=mask, automatic=auto, lsb_first=lsb))
    d.clk.value = d.pins.value = d.read_data.value = 0
    d.length.value = len(words)
    d.offset.value = offset
    d.expected.value = 0x53
    d.compare_mask.value = mask
    d.lsb_first.value = lsb
    d.auto_compare.value = auto

    async def edge():
        await Timer(9, unit="ns")
        response = words[int(d.read_addr.value)] if int(d.read_en.value) else 0xFFFFFFFF
        d.clk.value = 1
        await Timer(1, unit="ns")
        d.read_data.value = response
        await Timer(9, unit="ns")
        d.clk.value = 0

    for reset, start in [(1, 0), (0, 1), (0, 0)]:
        d.rst_n.value = not reset
        d.start.value = start
        await Timer(1, unit="ns")
        await edge()
    markers = []
    cursor = 0
    for t in range(1000):
        # Present the next bit continuously until the model samples it.
        pins = int(stream[cursor]) if cursor < len(stream) else 0
        d.pins.value = pins
        ref = model.step(pins)
        cursor += int(ref.sample is not None)
        await Timer(1, unit="ns")
        assert int(d.executing.value) and int(d.pc.value) == ref.pc, t
        assert int(d.sample_valid.value) == (ref.sample is not None), t
        assert int(d.byte_valid.value) == (ref.reception is not None), t
        if ref.reception:
            assert int(d.byte_value.value) == ref.reception.byte, t
        assert int(d.mismatch_event.value) == ref.mismatch_event, t
        marker = int(d.marker_id.value) if int(d.marker_valid.value) else None
        assert marker == ref.marker, t
        if marker is not None:
            markers.append(marker)
        await edge()
        checked = ref.reception is not None and ref.reception.mismatch is not None
        assert int(d.result_valid.value) == checked, t
        assert int(d.mismatch.value) == ref.mismatch_event, t
        assert int(d.fault.value) == 0 and int(d.halted.value) == ref.halted, t
        if ref.halted:
            assert cursor == len(stream)
            return markers
    raise AssertionError("program did not halt")


def decision(pc):
    # Branch on mismatch to marker 2, otherwise emit marker 1.
    return [I(Op.BRANCH, source=RESULT, level=1, target=pc + 3),
            I(Op.MARK, marker=1), I(Op.HALT), I(Op.MARK, marker=2), I(Op.HALT)]


@cocotb.test()
async def immediately_branch_on_eighth_bit(dut):
    program = [I(Op.DRIVE_SAMPLE)] * 8 + decision(8)
    for value, mask, expected in [(0x53, 255, 1), (0x52, 255, 2), (0x52, 254, 1)]:
        markers = await run(dut, program, f"{value:08b}", auto=True, mask=mask)
        assert markers == [expected]


@cocotb.test()
async def skipped_byte_retains_failure_after_clear(dut):
    sample = I(Op.DRIVE_SAMPLE, hold=3)
    program = [sample]*7 + [I(Op.DRIVE_SAMPLE, hold=3, compare=True)]
    program += [sample]*5 + [I(Op.DRIVE_SAMPLE, hold=3, clear_rx=True)] + [sample]*7
    program += decision(len(program))
    stream = f"{0x43:08b}"[::-1] + "11111" + f"{0x53:08b}"[::-1]
    assert await run(dut, program, stream, lsb=True, offset=2) == [2]
