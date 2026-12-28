# Assertion engine reference model

Use up to four rules per run. Run this example from `verification/`.
A request marker starts a ten-cycle timer. The FSM waits for pin 0
while an independent rule checks for a rising edge on that pin.

```python
from model.assertions import AssertionEngine, Deadline, Event
from model.executor import Executor
from model.instructions import Instruction, Op

request = Event("marker", 0)
monitor = AssertionEngine(Deadline(request, Event.rising(0), 10, halt=True))
program = [Instruction(Op.MARK, marker=0), Instruction(Op.WAIT, source=0, level=1),
           Instruction(Op.HALT)]
cpu = Executor([ins.encode() for ins in program], monitor=monitor)
for t in range(11):
    edge = cpu.step(pins=0)
assert edge.assertions.trigger and edge.halted
assert edge.assertions.first.cycle == 10
```

Change the input to `pins=int(t == 10)` to see an on-time response.
For a device that already holds its response high, WAIT can complete
without a rising edge. Choose the event that represents a real response.

## Sources

- `Event.rising(pin)` and `Event.falling(pin)` use pins 0–12.
  `Event("pattern", value=1, mask=3)` fires on entering the masked pattern.
  The first observation establishes a baseline. Both observations must
  be known on all selected pins.
- `Event("marker", id)` fires on MARK, including ID zero.
- `Event("byte")` fires on every assembled byte, including skipped checks.
  `Event("mismatch")` fires only on a newly failed comparison.
  Use `Count(Event("mismatch"), 0)` to flag every mismatch.

## Rule timing

- **Deadline** accepts a response from the request edge through the
  deadline edge inclusive. An overlap fails or is ignored according to
  `overlap="fail"` or `"ignore"`. Neither restarts the timer. A timeout
  takes priority over an overlapping request and clears the timer.
  Simultaneous request and response complete immediately when idle.
  When pending, they finish the old request and start the new one.
- **Count** flags every event above the expected count immediately.
  An optional `end` event checks for a short count and clears it.
- **Balance** adds one credit per request and consumes one per response.
  A response without credit fails immediately. An optional `end` flags
  remaining credits and clears them. Same-cycle requests count first.

Both counters include events on the end edge. Without an end event they
cannot detect missing traffic. Use a deadline to detect silence.

## Failure reporting

Read `edge.assertions.failures` for all violations on this edge. The
lowest numbered failing slot wins ties for `first`, which persists.
Only the first failing edge pulses `trigger`. Any failing rule with
`halt=True` stops execution after that edge and applies the output policy.
The default is to continue. Keep calling `step()` for a bounded number
of cycles after halt to monitor inputs without executing more instructions.
Attach a fresh engine at cycle zero for each program. For standalone
tests, call `monitor.step(...)` directly and `monitor.reset()` between runs.
