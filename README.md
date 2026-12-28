# Protocol Emulator ASIC

Protocol-agnostic event capture, storage, modification, and deterministic replay
for the Jane Street Tiny Tapeout competition.

programmable fsm w lut/ cgra / serv
run length encoder 

The initial MVP milestone is capture → store → replay. Event modification,
protocol demonstrations, and physical integration follow later.

## Layout

- `src/` contains the capture engine, event type and Tiny Tapeout wrapper.
- `test/` provides the Tiny Tapeout test and synthesis commands.
- `verification/`: cocotb tests, Python model, and simulation-only harness.
- `docs/decisions.md`: active record of agreed decisions, implications, and open choices.
- `docs/mvp-contract.md`: interface and timing contracts to settle before RTL.
- `AGENTS.md`: repository working guidelines.

## Development

The first executable slice tests capture using Icarus Verilog and cocotb.
`make -C verification help` lists the simulation commands.

Before implementing a block, resolve its relevant open decisions and document
its interfaces. Implement and test one architectural block at a time. Update
`docs/decisions.md` whenever a decision is made, revised, or found to block work.

## Run the instruction reference model

Run `make -C verification model` from the repo root with Python 3.9+.
The tests use only the standard library. See the [instruction format](docs/instructions.md)
for the proposed timing and encodings.

Try this from a Python prompt inside `verification/`:

```python
from model.instructions import Instruction, Op
from model.executor import Executor

program = [
    Instruction(Op.DRIVE, mask=1, value=1),
    Instruction(Op.OE, mask=1, value=1, hold=2),
    Instruction(Op.HALT),
]
cpu = Executor([ins.encode() for ins in program])
while not cpu.halted:
    print(cpu.step())
```

Each step accepts a 13-bit input snapshot and returns the executing PC
and outputs after the edge. Cycle 0 preloads high, cycles 1–2 enable
the pin, and cycle 3 releases it. Bound the number of steps for loops
and WAIT programs. Supply external input levels explicitly, including
any loopback. Without a receiver, use `step(mismatch=True)` or
`step(mismatch=False)` to inject a result.

## Simulate shared pins

The [pin model](verification/model/pins.py) connects the executor to
external drivers on eight bidirectional pins and five monitor inputs.
Run this from `verification/` to simulate I²C clock stretching on pin 1.

```python
from model.executor import Executor
from model.instructions import Instruction, Op
from model.pins import Drive, PinModel

wait = Instruction(Op.WAIT, source=1, level=1)
bus = PinModel(Executor([wait.encode(), 0]), pullups=0b10)
low = Drive(enables=0b10, value=0)
assert bus.step(low).before.high == 0       # Target holds SCL low
assert bus.step().before.high == 0b10      # Target releases SCL
assert bus.step().cycle.halted             # WAIT advanced to HALT
```

Pass all active external drivers on every step. Omitted drivers release
their pins. Each step returns `before` (what the FSM observes), `cycle`
(the executor result) and `after` (including updated chip outputs).
Check `floating` and `contention` masks alongside `high`. Reading an
unknown pin raises a model error before the edge commits.

## Receive and compare a byte

Attach a fresh [receiver](verification/model/receiver.py) to each run.
This example samples pin 0 eight times, MSB first, with a full-byte mask.

```python
from model.executor import Executor
from model.instructions import Instruction, Op
from model.receiver import Receiver

sample = Instruction(Op.DRIVE_SAMPLE).encode()
cpu = Executor([sample] * 8 + [0], slots=[(0, 0)], receiver=Receiver(expected=0x53))
for bit in "01000011":
    edge = cpu.step(int(bit))
assert edge.reception.byte == 0x43 and edge.mismatch_event
assert not cpu.step().mismatch_event and cpu.mismatch
```

Use `lsb_first=True` for UART data and `mask=0xF0` to check only the
upper nibble. With `automatic=False`, set `compare=True` on the eighth
sample of selected bytes. A skipped byte has `reception.mismatch=None`
and preserves the previous result for BRANCH. When using PinModel,
read these fields from `bus.step(...).cycle`.

## Monitor a running program

Attach an optional four-slot assertion engine for deadlines, event counts
and request/response balance. See the [timeout example](docs/assertions.md)
for event sources, halt behavior and first-failure reporting.

## Inspect a failure trace

The [trace capture example](docs/trace.md) records an extra word strobe
and two more transitions after the FSM halts. Run all model tests with
`make -C verification model`.

## Run integrated protocol simulations

Run `make -C verification protocols` for the Python integration tests
or `make -C verification model` for the full Python suite. The
[scenarios](verification/integration/protocols.py) execute encoded programs
against digital peers at a modeled 50 MHz. Clean runs check the transmitted
waveforms. Fault tests check the received data, rule, trigger cycle and
trace freeze.

| Transaction | Faults | Assertion slots |
| --- | --- | --- |
| UART 115200 baud, 8N1 request and reply | Silence, corrupt data, bad stop bit | 0 reply deadline, 1 mismatch, 2 framing |
| SPI mode 0, 1 MHz full duplex | Extra clock, corrupt or delayed MISO | 0 clock count, 1 mismatch |
| I²C single-byte read at address 0x50 | Stretched or stuck SCL, address NACK, corrupt data | 0 clock deadline, 1 NACK, 2 mismatch |

Try the SPI timing sweep from `verification/`:

```python
from integration.protocols import spi

for offset in (2, 8, 12):
    run = spi(delay=32, sample_offset=offset)
    print(offset, run.received, run.trace.failure)
```

The peer sees each output change on the next tick. With 32 more ticks
of injected delay and a 25-cycle low phase, offset 8 is the first valid
sample in this experiment. Use `list(run.trace.timeline())` to inspect
the retained pin transitions. These digital examples assume ideal edges
and scripted peers. They do not measure physical timing margins.

## Verify the standalone instruction decoder

Run `make -C verification decoder` to compare the SystemVerilog decoder
against Python with directed and randomized words. The Tiny Tapeout top
still targets capture only.

## Run the First RTL Test

The capture engine is implemented; buffer and replay remain placeholders.
The cocotb suite sends a synthetic UART frame and checks event timing against a
Python model, plus simultaneous transitions, stalls, overflow, and reset.

With Python 3.9–3.13 and Icarus Verilog 12.0 available
(this machine uses `/usr/bin/python3` for the virtual environment):

```sh
/usr/bin/python3 -m venv .venv
.venv/bin/python -m pip install -r verification/requirements.txt
make -C verification
make -C verification WAVES=1
```

Waveforms are generated under `verification/sim_build/`. Tests currently use two
pins and an eight-bit delta. This verifies sampled capture, not external pin
synchronization, event storage, or replay.

## Tiny Tapeout bring-up

The [pin guide](docs/info.md) describes the capture-only build. The
[project metadata](info.yaml) selects IHP CMOS5L 8×4 in combination with
the GDS workflow. The 50 MHz target matches the template's 20 ns constraint.
These settings and the pinout are provisional.

From the repository root, run these checks with Yosys and the simulation
dependencies above.

```sh
make -C test synth
make -C test
```

The first command checks generic synthesis. The second tests the wrapper
through its pins. Keep the ordered RTL list in `info.yaml` and `test/Makefile`
in sync. On push, GitHub Actions runs both test suites, builds the datasheet
and runs the Tiny Tapeout GDS build, precheck and gate-level test.
The gate-level job supplies the CMOS5L cell models and routed netlist
for `make -C test GATES=yes`.

The flow, configuration and test harness are adapted from the
[Tiny Tapeout IHP template](https://github.com/TinyTapeout/ttihp-verilog-template/tree/3b87b05b738e62103995470f655c4d218d6407fb)
under its [Apache 2.0 license](LICENSE.tinytapeout).
