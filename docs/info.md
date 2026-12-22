## How it works

This first build measures time between changes on two synchronous digital
inputs. Start records a baseline. Each later change produces one event with
the number of rising clock edges since the baseline or previous change,
a mask of the pins that changed and the new two-bit sample.

While selected, UIO[6:0] are outputs. UIO[7] stays unused with its driver off.
UO[7:0] gives the elapsed cycle count. UIO[1:0] holds the sample, UIO[3:2]
the mask, UIO[4] event valid, UIO[5] capture active and UIO[6] overflow.
Only interpret the event fields while valid is high.

## How to test

Drive UI[1:0] and the control inputs synchronously. Assert reset low for
two rising edges, then release it. Hold UI[4] (ready) low for this example.
Pulse UI[2] (start) for one rising edge with a sample of 01. Hold that
sample for two more rising edges and change it to 10 on the third.
Expect UO = 3, mask = 11, sample = 10 and valid = 1.

Raise ready to accept the event on the next rising edge. Pulse UI[3]
(stop) to end capture. Stop preserves pending data. Another change during
a stall or a gap of 256 cycles stops capture and raises overflow.
Drain any pending event before starting again.

## External hardware

Use a synchronous digital stimulus source and a logic analyzer for a bench
test. This build has no input synchronizers, recording memory or replay.
The simulation uses the same external pin interface.
