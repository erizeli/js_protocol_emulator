# Trace capture reference model

Attach a fresh TraceCapture to the executor at cycle zero. The example
below runs from `verification/`. A rising edge on pin 1 represents a
word strobe. The second strobe violates the one-word limit.

```python
from model.assertions import AssertionEngine, Count, Event
from model.executor import Executor
from model.instructions import Instruction, Op
from model.trace import TraceCapture

trace = TraceCapture([1], post_events=2, timeout=10)
monitor = AssertionEngine(Count(Event.rising(1), expected=1, halt=True))
wait = Instruction(Op.WAIT, source=0, level=1)
cpu = Executor([wait.encode(), 0], monitor=monitor, trace=trace)
for pins in (0, 2, 0, 2, 0, 2):
    cpu.step(pins)
assert trace.failure.cycle == 3 and trace.failure.slot == 0
assert trace.freeze_cycle == 5
assert [t for t, event in trace.timeline()] == [1, 2, 3, 4, 5]
```

## Sampling and readback

- Select one to eight distinct input IDs from 0–12. The first selected
  pin maps to bit 0. Inputs are sampled before the clock edge. Floating
  or contested selected pins raise a simulation error.
- Cycle zero establishes the initial value. Each transition stores one
  32-bit word with cycle delta [31:16], XOR mask [15:8] and full new
  value [7:0]. An unchanged sample at delta 65,535 writes a zero-mask
  timing extension. A change at that boundary needs only one word.
- The circular buffer retains the latest 256 words by default.
  Read `trace.words` or `trace.events` oldest first. After wraparound,
  `base_cycle` and `base_value` describe the state just before the
  retained sequence. Use `trace.timeline()` for absolute timestamps.

## Trigger window

The first failure latches its slot, cycle and reason even on a quiet bus.
The trigger edge belongs to history. Freeze after `post_events` subsequent
stored words or `timeout` cycles, whichever comes first. Zero events
freezes on the trigger edge. Include the timeout edge and favor the event
limit on a tie. Timing extensions count toward the quota.
For a full 256-word ring, a limit of 64 preserves at least 192 words
from the history, including any word on the trigger edge. Failure
metadata is separate from the ring.

With a monitor attached, continue stepping after halt until frozen or
until the test's cycle limit. Normal completion freezes an untriggered trace.
Use `reset()` to rearm a standalone trace before a new run.
