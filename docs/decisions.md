# Decision Log

Maintain this file throughout development. Record each decision's status,
rationale, implications, and any superseding decision. Recommendations are
not accepted decisions. Resolve relevant open entries before implementing RTL.

## Accepted

### D01 — Protocol-agnostic events

Source: `AGENTS.md`. Events contain `delta_time`, `pin_mask`, and `pin_value`.
Protocol interpretation belongs outside the core event path. Field widths and
exact timing semantics remain open (O01).

### D02 — RTL and interface conventions

Source: `AGENTS.md`. Use synthesizable, vendor-independent SystemVerilog,
ready/valid streaming interfaces, and synchronous active-low reset.
Simulation-only constructs belong in `verification/`. Capture must explicitly
handle transitions arriving while its output is stalled (O03).

### D03 — Verification and area constraints

Source: `AGENTS.md`. Use cocotb and a Python reference model, standalone block
tests, and cycle-accurate replay checks. Target Tiny Tapeout IHP CMOS5L and
favor small storage and simple datapaths; discuss area implications before
adding large structures.

### D04 — Initial milestone and scaffold

Source: approved MVP setup plan. Begin with capture → store → replay and shared
event definitions. Defer event processing, protocol demonstrations, and physical
integration. This scaffold supplies documentation only, without RTL behavior
or runnable verification.

## Open Decisions

### O01 — Event representation and time

Choose pin count, delta width, clock-cycle units, first-event baseline,
simultaneous-transition encoding, and zero-delta legality. These choices affect
every block and the reference model; resolve before defining `event_t`.

### O02 — Input sampling

Choose the capture input contract and synchronization ownership. Recommended:
capture accepts synchronized samples; a later frontend handles external pins.
Document synchronization latency and minimum observable pulse duration.

### O03 — Capture stalls and long idle intervals

Choose buffering and overflow behavior when output is stalled, plus delta-counter
overflow behavior. Physical inputs cannot obey backpressure. Specify whether
capture stops or loses events and how software observes the error.

### O04 — Storage organization

Choose depth, consuming FIFO versus retained sequence, read latency, full/empty
behavior, and capture/replay concurrency. Recommended: small retained storage
with separate capture and replay phases. Estimate area before selecting depth.

### O05 — Replay schedule

Choose start-cycle semantics, initial output state, masked updates, prefetch,
completion, and underrun behavior. Stream stalls must not silently alter timing.
Resolve how output drive enables are represented for eventual pin integration.

### O06 — Control and sequence boundaries

Define clear, capture start/stop, replay start, busy, done, error reporting,
reset state, and recorded-length/end-of-sequence signaling. Decide how invalid
or overlapping commands behave and how initial pin state is retained.

### O07 — Verification toolchain

Select a compatible simulator and pin Python/cocotb versions. Establish block
and integration commands, compile order, and CI after runnable tests exist.

## Recording Future Decisions

For each resolved entry, add an accepted decision with rationale and implications,
mark the open entry resolved with its decision ID, and update `mvp-contract.md`.
Keep superseded decisions for context; do not silently erase prior agreements.

## First Executable Slice — 2026-10-11

### D05 — Capture-only simulation milestone

Implementation choice under the requested RTL/test work: first verify capture
with a Python-generated UART 8N1 frame (0xA5, eight core cycles per bit).
Buffer and replay remain placeholders; this milestone does not verify replay.
No physical UART baud rate or final chip clock is selected.

### D06 — Initial capture contract

Use two pins and an eight-bit delta for the simulation MVP, defined in
`event_pkg.sv`. Capture receives synchronous samples; external synchronization
is deferred. Start samples a baseline; the next edge is cycle 1. Each transition
records a positive cycle delta, XOR mask, and full new sample. Simultaneous
changes produce one event. These resolve O01/O02 for this slice only.

A single output slot holds payload stable until handshake. A handshake and new
transition may occur together. If a blocked slot receives another transition,
capture stops with sticky overflow while retaining the pending event. A gap of
256 cycles also stops capture, even without a transition; a transition at 255
cycles is legal. This resolves O03 for this slice without extra storage.

Reset clears all state. Start is accepted only while inactive with no pending
event, and clears overflow. Stop suppresses capture on its edge but does not
discard pending output. Reset has highest priority, then accepted start, stop,
and capture. Repeated start while active is ignored. These partially resolve
O06; full sequence metadata and buffer/replay control remain open.

### D07 — Initial simulation toolchain

Use Icarus Verilog 12.0 and cocotb 2.0.1 in a repository-local virtual environment.
Use Python 3.9–3.13; the default Python 3.14 is incompatible with this cocotb pin.
On this machine the environment is created with `/usr/bin/python3`.
The capture test runner follows cocotb's Makefile interface:
https://docs.cocotb.org/en/v2.0.0/quickstart.html
O07 is resolved for capture simulation; CI and other block targets are deferred.

## Organizer Requirements — Recorded 2026-10-11

The [December update](#competition-update--2026-12-21) supersedes the
October tile, template and deadline guidance below and the 6x4 assumption in O09.

Source: Jane Street organizer email supplied by Ayush in chat. These are email
requirements and guidance, not independently checked current template availability.

- Design to 6x4 CMOS5L tiles for now. The planned maximum is 8x4; the email
  expects a template around mid-October. Do not assume that upgrade is available.
- IHP SRAM macros are permitted, including multiple macros, provided the design
  fits and passes precheck. Permission does not select SRAM for our event buffer.
- Available I/O: eight inputs, eight outputs, and eight bidirectional digital
  pins, plus clock and reset. The two-pin MVP is not the final pin allocation.
- There is no required clock frequency or protocol speed. Choose a clock that
  meets demonstrated protocol timing and closes timing after place-and-route.
  UART, SPI modes 0–3, and I2C at 100/400 kHz are suggested starting targets.
  Concurrent protocols and both controller/target roles are optional advantages.
- The fabricated chip must be reprogrammable for new protocols. A CPU is not
  required, but software tooling and example programs/bitstreams are required.
  Capture and replay alone do not yet demonstrate this capability.
- Program loading is our responsibility; the demo-board microcontroller is a
  suggested host. Deselection powers down the design and loses state, so reset
  and program reload must establish a known operating state.
- External pull-ups, transceivers, and level shifters are permitted and must be
  documented. The email describes 3.3 V demo-board I/O and says pad performance
  is not yet characterized; do not infer a maximum signal rate from that voltage.
- Submit a public repository by January 18, 2027 with RTL, tests, passing Tiny
  Tapeout GDS/precheck, architecture/programming documentation, software tools,
  examples, and verification write-up. Describe AI usage. Video is optional.
  Development may remain private before submission.

### O08 — Programmability and host loading

Choose the minimal programmable operations needed for new protocols: for
example, timed output changes, input waits, branching, and repetition. These
are candidate operations, not a selected instruction set. Decide what runs on
chip versus host, how a program is loaded, and what software translates it.
Resolve before committing to the event-processor architecture or shared storage.

### O09 — Physical integration and protocol demonstrations

Choose final pin allocation, bidirectional drive control, reset/reload sequence,
protocol speeds, clock target, and buffer implementation/depth. Start with the
6x4 budget and verify resource/timing results in the Tiny Tapeout flow early.
SRAM is an option to evaluate rather than a reason to enlarge storage now.

### O10 — Submission preparation

Track public-repository readiness, GDS/precheck, software examples, verification
documentation, AI-use description, and any external hardware requirements.
Deadline from the email: January 18, 2027; no cutoff time/timezone was specified.

## Architecture Candidates — 2026-10-13

Source: professor suggestions relayed by Ayush. These are candidates for O08,
not accepted architecture changes or established novelty claims.

- Programmable FSM with LUT: load state/condition-to-action rules after
  fabrication. Could react to inputs and timer expiration, with counters and
  shift registers supplying timing/data operations. Evaluate table size,
  condition selection, and configuration software before implementation.
- CGRA: configure operations and connections among reusable processing blocks.
  Could provide parallel timing, bit handling, and checking. Evaluate routing,
  configuration storage, and software-mapping cost against the tile budget.
- Run-length encoding: store stable sample values with durations to conserve
  event memory. Existing transition/delta capture already avoids repeated
  samples, but is not a complete run-length stream: final idle duration and
  long runs need representation. Compression does not provide programmability
  by itself and may expand data when transitions occur every cycle.

Suggested next comparison: express one UART transmitter and one input-dependent
exchange using candidate FSM operations, then estimate state/configuration
storage. This is a proposed evaluation, not authorization to implement new RTL.

## Competition update — 2026-12-21

The [organizer FAQ](https://blog.janestreet.com/protocol-emulator-asic-competition/)
now confirms **8x4** as the maximum. Smaller entries are allowed. Use the
[IHP template on main](https://github.com/TinyTapeout/ttihp-verilog-template)
for CMOS5L. The deadline is **January 18, 2027 at 11:59 pm AoE**
(January 19 at 3:59 am Pacific). The final form is still pending on the blog.

O10 requires a public open-source repository with RTL, tests, passing Tiny
Tapeout GDS and precheck, architecture and programming documentation, tooling,
example programs, and a verification write-up covering AI use. The organizers
strongly recommend gate-level simulation and emphasize flexibility and clarity.

### O08 and O09 — Next checks

- At `be4623b`, capture passes six cocotb tests and Verilator lint. Local
  Yosys 0.58 rejects the wildcard import in `src/capture_engine.sv`. A temporary
  copy using explicit package names for both internal widths passed generic
  synthesis and all six tests. The official physical flow remains untested.
- Choose a clock and timing range together. At an illustrative 10 MHz,
  115200 baud takes about 87 cycles per bit. UART 8N1 byte 0x00 holds low
  for about 781 cycles, exceeding the current 255-cycle limit. Test long
  holds, the final idle interval, back-to-back edges and full storage.
- Evaluate a small reloadable sequencer with timed pin updates, drive/release,
  input sampling, conditional jumps and bounded waits. Prove the same RTL
  can change its response after loading a different program. This remains
  a proposal. The buffer depth, program encoding and host interface are open.
- [Sophos](https://github.com/OliverKlug/sophos-protocol-emulator/blob/main/ISA.md)
  describes timed replay, [Wirelingo](https://github.com/josusanmartin/wirelingo/blob/main/docs/demos.md)
  turns a capture into a responder, and the
  [Protocol Inference Tile](https://github.com/mrnathanhumphrey-droid/protocol-emulator-asic)
  describes inferring a protocol and simulating it. Test an editable recording
  with a live input wait and a timeout against early, late and missing responses.
  Measure the difference from fixed replay before making any novelty claim.

### D08 — Capture bring-up on Tiny Tapeout

Use the CMOS5L IHP template at `3b87b05` and its `ttihp27a` actions.
Explicit package references in the capture engine fix the Yosys 0.58
import error above without changing the ports or event format.

For an initial 8×4 build, keep the default 20 ns constraint and expose
the existing synchronous capture interface through a [temporary pinout](info.md).
The top-level test uses only the chip pins so it can also run on the routed
netlist. Generic synthesis does not establish timing closure or precheck.
O08 and O09 remain open for the programming model, final pinout, clock,
sampling, storage and handling long gaps.

## Architecture planning — 2026-12-26

The [capture-only build at 12c4599](https://github.com/erizeli/js_protocol_emulator/actions/runs/50982640119)
passed GDS, precheck and gate-level simulation. Recheck after adding the
programmable datapath and memory.

### O11 — Concurrent emulation and monitoring (resolved by D09)

Can the chip keep counting response events and enforcing a deadline while
its protocol program waits or drives pins? A small independent monitor
could latch the first failed rule, pulse a scope trigger and freeze recent
events. Sharing one instruction stream saves logic but requires proving
it can observe all relevant events. Two independent programmable engines
offer more flexibility at extra memory and verification cost.

Proposed acceptance test: start a read, inject an extra word while the
protocol program waits, and verify the monitor flags the unexpected word
on its observation edge. Use a separate timeout for missing responses.
Python can compare repeated runs.

### D09 — Programmable protocol FSM with independent assertion engine

Selected option B. The monitor can check events and deadlines every cycle,
including while the protocol FSM waits or drives outputs. This costs
additional logic but avoids scheduling checks into the protocol program.
Monitor capabilities and trace storage remain open.

### O12 — Protocol FSM programming model (resolved by D10)

Choose between a state table, sequential instructions, or timed instructions
that combine a pin action with a delay. Check the choice against UART output,
SPI clock and data changes, and waiting for an I2C acknowledgment.
Instruction width and memory depth remain open.

### D10 — Timed instructions for the protocol FSM

Selected option C. A program can combine a pin update and its hold duration
in one instruction. This makes waveform timing explicit while D09's monitor
continues checking inputs. Instruction encoding, branch timing and wait
semantics remain open.

### O13 — Assertion engine scope (resolved by D11)

Choose whether to support deadlines alone, add event counting and balance
checks, or also compare runs on chip. A balance check can flag excess output
early. Missing output requires a transaction boundary or deadline.

### D11 — Timing, event counts and balance checks

Selected option B. Check deadlines, event counts and the balance between
two event streams in hardware. This supports detecting extra words during
a transfer and missing words at completion or timeout. Compare separate
experiments in Python to limit on-chip storage.

### O14 — Trace retention (resolved by D12)

Choose how to divide limited trace storage between events before and
after a failure. Keep the first failed rule and its timing available
even if the monitored signals stop changing.

### D12 — Programmable pre- and post-trigger capture

Selected option C. Keep recent events in a circular buffer. On the first
failure, latch the rule and timestamp independently of pin activity. Freeze
after the configured number of additional events or a timeout, whichever
comes first. This preserves context even when a device goes silent.
The pre/post split is adjustable. No default ratio has been selected.

### O15 — Trace depth and storage implementation (depth resolved by D13)

Choose the initial event capacity separately from the physical storage.
Include metadata and any changes in event width when sizing the buffer.

### D13 — 256-event circular trace buffer

Selected option B. Target 256 total events shared between pre- and
post-trigger history. At 12 bits per event this is 384 bytes of payload.
Prefer IHP SRAM pending final width, macro fit and integration checks.
Budget separately for trigger metadata, pointers and program storage.

### D14 — Four-wire SPI host interface

Selected option B. The ASIC acts as an SPI target for program loading,
assertion configuration and trace readback. The demo board microcontroller
bridges Python to SPI. Reserve three dedicated inputs and one dedicated
output to keep all eight bidirectional pins available. Exact pin numbers,
SPI timing and command encoding remain open.

### O16 — Protocol and trigger pin allocation (resolved by D15)

After SPI, five dedicated inputs, seven dedicated outputs and eight
bidirectional pins remain. Decide which signals the monitor can observe
and whether to reserve an external failure trigger.

### D15 — Flexible protocol pins and dedicated failure trigger

Selected option B. Reserve eight bidirectional protocol pins, five extra
monitor inputs, six extra stimulus outputs and one failure trigger for
a scope or FPGA. The monitor can observe the eight protocol pins and
five dedicated inputs. Trace channel selection and width remain open.

### O17 — Monitor event sources (resolved by D16)

Decide how the monitor recognizes events such as completed words. Pin
events provide independent evidence. Protocol FSM markers expose internal
milestones but cannot independently verify the FSM's interpretation.

### D16 — Pin events and programmable FSM markers

Selected option B. The protocol FSM decodes traffic and emits markers
such as WORD_RECEIVED. The assertion engine can also check pin edges
and patterns directly. A marker alone cannot verify the decoder itself.

### O18 — Trace channel selection (resolved by D17)

Choose how many of the 13 observable pins to record per run. With an
8-bit delta, a mask and a value per channel, each event uses 8 + 2N bits
for N channels. Marker storage and long gaps need separate decisions.

### D17 — Eight selectable trace pins

Selected option B. Choose eight of the 13 observable pins per recording.
All 13 remain available for assertion checks. An 8-bit delta plus an 8-bit
mask and value costs 24 bits per event, or 768 bytes for 256 entries,
before metadata. This supersedes the two-pin storage estimate in D13.

### O19 — Long gaps between transitions (resolved by D18)

Choose how to preserve timing beyond 255 cycles without stopping capture.
Account for the effect of idle periods on pre-trigger history.

### D18 — 16-bit deltas with timing extensions

Selected option C. A 16-bit cycle delta, 8-bit mask and 8-bit value
use 32 bits per entry, or 1 KiB for 256 entries before metadata.
Use timing-only entries for gaps beyond 65,535 cycles. These consume
trace slots and can displace pre-trigger history during long idle periods.
This supersedes D17's size estimate. The current RTL still uses D06.

### O20 — Instruction width (resolved by D19)

Choose how to encode timed actions and their operands in program memory.

### D19 — Fixed 32-bit protocol instructions

Selected option B. Each instruction occupies one 32-bit word. Use
operation-specific fields or multiple instructions when operands do
not fit. Exact encodings and execution timing remain open.

### O21 — Protocol program depth (resolved by D20)

Choose the number of instruction words independently of the trace buffer.
Check example program sizes and SRAM fit before finalizing capacity.

### D20 — 256 protocol instructions

Selected option B. Reserve 256 × 32 bits (1 KiB) for the SPI-loaded
protocol program. Together with D18 this budgets 2 KiB before assertion
configuration and metadata. Check program fit and physical memory area.

### O22 — Concurrent assertion rules (resolved by D21)

Choose how many independently configured timing, count or balance rules
can run concurrently without relying on protocol instruction scheduling.

### D21 — Four concurrent assertion slots

Selected option B. Four independently configurable rules run in parallel
with the protocol FSM. Check area and timing after synthesis.

### O23 — Overlapping requests in a deadline rule (resolved by D22)

Decide how a slot handles a new request while it awaits a response.
Restarting the timer could hide a missed deadline on the first request.

### D22 — Configurable overlap handling

Selected option B. Each deadline rule tracks one outstanding request.
An overlapping request either flags a violation or is ignored, as configured.
Neither mode restarts the first deadline. A separate balance rule can count
outstanding requests but cannot check their individual deadlines.

### O24 — Protocol execution after an assertion fails (resolved by D23)

Decide whether stimulus continues or stops while the monitor collects
post-trigger evidence. Stopping mid-transfer may alter the observed failure.

### D23 — Configurable failure action per assertion

Selected option C. Each rule can halt protocol execution or let it continue.
In either case, the first failure triggers external instruments and starts
D12's post-trigger capture. The monitor and trace timeout keep running
even when the protocol FSM halts.

### O25 — Output state on halt (resolved by D24)

Decide what happens to driven protocol pins when an assertion halts the
FSM. Dedicated outputs cannot be released like bidirectional pins.

### D24 — Configurable output state on halt

Selected option C. Default to releasing bidirectional pins and driving
configured idle levels on dedicated stimulus outputs. Allow holding the
last values and output enables for debugging.

### D25 — Initial core clock target

Selected option B. Target 50 MHz (20 ns per cycle), matching the capture
build. Recheck timing after place-and-route with the complete design.

### D26 — Configurable condition-action rules

Selected option B. Python translates each assertion into configuration
fields for event sources, condition, threshold and failure action.
All four slots evaluate independently without fetching instructions.
Exact register layouts remain open.

### D27 — Separate program and trace SRAM banks

Selected option B. Use two independent 256 × 32-bit banks (1 KiB each).
One stores protocol instructions. The other holds the circular trace.
This lets the FSM fetch an instruction while the capture engine writes
a trace entry in the same cycle. Verify macro fit in the 8×4 layout,
read latency and timing. Define host access during execution before
integration.

### O26 — Protocol instruction encoding and timing

The [v0 instruction proposal](instructions.md) uses a 3-bit opcode,
two output banks and a 12-bit hold field. The UART example fits in
13 words. Check SPI and I2C examples, branch latency and back-to-back
one-cycle updates before freezing the encoding for RTL.

### O27 — Receive data handling

The [SPI and I²C walkthroughs](instructions.md#spi-mode-0-example)
support transmit, clock stretching and ACK branching with v0. Choose
between offline Python decoding of captured pins and an on-chip sample
and shift operation for live byte checks. The latter needs a way to
consume the assembled byte and a defined sampling edge.

### D28 — On-chip byte reception and comparison (resolves O27)

Selected option B. Add a shift register to assemble eight sampled bits
and compare the byte against a programmed value. Let the FSM report a
mismatch to the assertion engine through a marker. Keep pin capture
available for independent offline analysis. A marker occurs after the
comparison and may lag the final sampled bit.

### O28 — Scheduling input samples

Should sampling use a separate instruction or run alongside a timed
output action? At 1 MHz SPI and a 50 MHz core, a one-cycle sample
inside a 25-cycle high phase leaves 24 cycles for other instructions.
Check the sampling point against input latency. Separate instructions
cannot fit inside a one-cycle half-period alongside a clock update.
Opcode allocation, bit order and comparison timing remain open.

### D29 — Sample during a timed action (resolves O28)

Selected option B. A timed instruction can shift in one input bit
without extending its hold or consuming another program word.
For SPI, the clock can stay high for exactly 25 cycles including
the sample. The encoding and sample point are still proposals.

### O29 — Sample point within a hold

Choose a fixed midpoint, the final cycle or a programmable offset.
For a 25-cycle hold starting at t, the midpoint is t + 12 and the
last cycle is t + 24. Verify input latency and device timing before
setting a minimum supported hold.

### D30 — Programmable sample offset (resolves O29)

Selected option C. For a hold of N cycles starting at t, sample once
at t + offset, where 0 ≤ offset < N. Offset zero reads the input
available at the launch edge, before any response to the new output.
At 50 MHz, adjacent settings are 20 ns apart. Account for input path
latency when interpreting a sweep.

### O30 — Where to store the sample offset

The proposed opcode 111 has no free bits. A shared 8-bit setting per
run preserves the full 256-cycle hold and permits sweeps without
rewriting the program. Per-instruction timing would need a different
encoding or a way to select among configured offsets.

### D31 — Four programmable sample offsets (resolves O30)

Selected option C. Configure four offsets before a run. Each sampling
instruction selects one with two bits, so the sample point can change
within a transaction. Each selected offset must be less than the hold.

### O31 — Making room for the selector

Compare a 6-bit hold with direct pin selection against an 8-bit hold
with the input pin configured alongside each offset. Only combined
sampling instructions are affected.

### D32 — Four input pin and offset pairs (resolves O31)

Selected option B. Each slot stores a 4-bit pin ID and an 8-bit
offset. DRIVE_SAMPLE selects a slot with bits 11–10, reserves bits
9–8 as zero and keeps an 8-bit hold field. A program can use four
distinct pairs per run, including multiple offsets for the same pin.
See the [encoding and examples](instructions.md#combined-sampling-d29d32).

### D33 — Masked receive-byte comparison

Selected option B. Configure an 8-bit expected value and an 8-bit
mask. A 1 checks the corresponding bit and a 0 ignores it. This lets
a rule check status flags even when other bits change. Comparison
timing and bit assembly order remain open.

### D34 — Configurable comparison timing

Selected option C. Automatic mode applies D33 to every completed
eight-bit group. Explicit mode checks only bytes selected by the FSM.
This choice is independent of whether the chip drives pins or listens.
The explicit request encoding and receive bit order remain open.

### D35 — Receive bit order per program

Selected option B. Configure LSB-first or MSB-first once per program.
The receiver assembles the byte before masked comparison. Changing
bit order requires a new run. No instruction bits are needed.

### D36 — Explicit comparison flag

Selected option B. DRIVE_SAMPLE bit 8 requests masked comparison on
the eighth sample in explicit mode. The comparison includes the new
bit without extending the hold. Automatic mode checks every byte
regardless of the flag. Bit 9 remains reserved.

### D37 — Mismatch event and conditional branch

Selected option C. A failed comparison emits a mismatch event to the
assertion engine. The FSM can branch on the comparison result without
an explicit MARK. Configure the assertion to continue execution if the
program needs to retry. A halt prevents the recovery branch from running.
Branch encoding and result lifetime remain open.

### D38 — Retain the last comparison result

Selected option B. During a run, only a completed comparison replaces
the previous result. Skipped bytes and branches leave it unchanged.
The FSM can finish a transaction before branching. Define behavior
before the first comparison separately.

### O32 — Instruction reference model assumptions

The [Python executor](../verification/model/executor.py) starts at PC 0
with outputs released and dedicated stimulus at configured idle. It
uses proposed BRANCH source 13 and two-cycle branch/jump timing. Until
RTL behavior is settled, the model reports errors for a result branch
before any comparison, invalid encodings and execution outside the
loaded program. These checks help catch program mistakes. Decide how
hardware handles these cases and verify fetch timing against SRAM.

### O33 — Pin timing assumptions in the Python model

External drivers are stable across each modeled edge. The FSM observes
the pre-edge levels. New output values and enables take effect after
sampling. Pull-ups act immediately on released lines. Floating and
contested inputs raise a simulation error only when read by the FSM.
These are verification assumptions. Synchronizer latency, physical
rise times and hardware handling of unstable inputs remain open.

### O34 — Receiver timing assumptions in the Python model

One receiver groups all DRIVE_SAMPLE strobes in a run into successive
eight-bit bytes, even across different slots. The program must exclude
framing and ACK bits. In explicit mode, only the eighth flag matters.
HALT does not flush a partial byte. The model pulses mismatch on the
eighth sample and allows a branch on the next edge. Confirm this timing
against RTL and decide whether a partial byte needs an explicit reset.

### O35 — Assertion model timing and arbitration

The [model](assertions.md) accepts a response on the deadline edge,
counts events before checking an end marker, and uses the lowest
slot index to break simultaneous first-failure ties. Any failing
halt rule stops the FSM after the current edge. The monitor continues
independently. Confirm these conventions and choose counter widths
and overflow policy before RTL. Python counters are unbounded.

### O36 — Trace window boundaries and readback

The [trace model](trace.md) records the trigger edge before counting
later transitions. It includes the timeout edge. Timing extensions
consume ring slots but do not count toward the post-trigger target.
A selected unknown pin raises a model error. Confirm these conventions
and the baseline and trigger metadata readback interface before RTL.

## Pre-RTL review

The Python model passes 69 tests. The Tiny Tapeout top still implements
capture only. Review decoder faults first, then fetch and memory timing,
input synchronization, reset and host control, receiver behavior,
assertion counters and arbitration, and trace readback. Macro fit and
timing require physical checks.

### O37 — Execution faults (resolved by D39)

Python rejects malformed instructions, out-of-program execution and
branches without a valid comparison result. Decide whether hardware
should rely on host validation, halt with a readable fault, or skip
the offending instruction. A fault halt would suppress the invalid
instruction's effects and apply D24. Keep this distinct from a valid
program detecting an external protocol violation.

### D39 — Hardware fault detection and halt

Selected option B. Suppress the offending instruction's effects, halt
the FSM under D24 and latch a host-readable execution fault code.
Detect malformed instructions, execution outside the loaded program
and result branches before the first comparison. Keep execution faults
distinct from assertion failures. The Python model still raises exceptions.

### O38 — Program SRAM fetch timing (resolved by D40)

Choose whether to prefetch the next sequential word or budget a separate
fetch cycle. The current model assumes consecutive one-cycle operations
and two cycles for JUMP and either BRANCH outcome. Verify the selected
SRAM's latency, throughput and physical fit before finalizing timing.

### D40 — Single instruction prefetch register

Selected option A for buffer depth. Keep one 32-bit prefetched word
alongside the current instruction. Preserve it across holds and waits.
Discard wrong-path words and pending reads on redirects before execution
or fault checks. Target consecutive one-cycle instructions and two-cycle
branches and jumps. Verify these against SRAM latency, throughput and
placement. The working assumption is a one-cycle synchronous read.

### O39 — Input synchronization (resolved by D41)

Choose the input path for the 13 observable pins. Keep the FSM,
receiver, assertions and trace aligned. Account for input latency in
the Python model, sample offsets and deadline tests before RTL signoff.

### D41 — Shared two-stage input synchronization

Selected option A. Use two flip-flops per observable pin (26 total)
without bypass. Feed the FSM, receiver, assertions and trace from the
same second-stage outputs. This reduces the risk of metastability
propagating. Short pulses can be missed and multi-pin changes may
appear on different cycles. Model two pipeline stages and retest sample
offsets, trace timestamps and deadlines. O33 still describes the current
Python model.

### O40 — Restarting an experiment (resolved by D42)

Keep synchronous active-low hardware reset. Decide whether a host
command can restart a loaded program while preserving configuration.
Define which run state is cleared and when trace history is discarded.

### D42 — Hardware reset and software restart

Selected option B. Synchronous active-low hardware reset clears
configuration and invalidates the program. Software restart preserves
the loaded program and configuration, clears execution and prefetch
state, partial reception, comparison results, faults, assertion state
and trace history, then starts at PC 0. Read any needed trace before
restarting. Invalidating storage does not require erasing SRAM.

### O41 — SPI host access during execution (resolved by D43)

Decide whether the host can poll status, read trace data or modify
the program and configuration while a run is active. Account for
post-trigger capture continuing after an FSM halt.

### D43 — Status polling and frozen trace readback

Selected option B. Allow SPI status polling throughout a run. Permit
trace readback only after capture freezes, even if the FSM continues.
Block program and configuration writes during a run. An FSM halt alone
does not imply post-trigger capture has finished.

### O42 — Trace readback without a failure (resolved by D44)

The model keeps rolling until an assertion triggers. Decide how a
successful run or a program stuck in WAIT can produce a frozen trace
for readback before D42 restart discards the evidence.

### D44 — Freeze on normal completion or host request

Selected option B. Freeze the rolling trace on normal HALT or an SPI
freeze command. A manual freeze leaves the FSM running. Preserve D12
post-trigger capture when an assertion has fired. The Python model
still implements only assertion-triggered freezing.

### O43 — Partial-byte recovery during a run (resolved by D45)

An interrupted byte leaves samples in the receiver. Decide how a
program can discard them before sampling a new frame without restarting
the experiment or clearing the last completed comparison.

### D45 — Clear partial reception before sampling

Selected option B. DRIVE_SAMPLE bit 9 (CLEAR_RX) supersedes D36's
reservation. At the configured sample edge, discard the partial byte
and reset the bit count before accepting this sample as bit one.
Preserve the last completed comparison (D38). The Python model and decoder RTL support this flag.

### O44 — Assertion deadline width (resolved by D46)

Choose how many core cycles each deadline rule can wait. At 50 MHz,
the integration examples use 868 cycles for UART and 100 for I²C.
Longer device response times may require wider timers.

### D46 — 24-bit assertion deadlines

Selected option C. Each deadline slot supports 1 through 16,777,215
core cycles in one-cycle increments (20 ns to 335.5443 ms at 50 MHz).
Parameterize the RTL width and verify area and timing after synthesis.
The current Python model does not enforce the upper bound.

### O45 — Event count and balance capacity (resolved by D47)

Each slot runs one rule at a time. Consider reusing its 24-bit deadline
counter for event counts and outstanding requests. Compare narrower
limits against the hardware cost of increment and decrement logic.
Overflow behavior remains open.

### D47 — Shared 24-bit counter per assertion slot

Selected option C. Each of the four slots reuses its own 24-bit counter
for its configured rule. Event counts and outstanding requests range
from 0 to 16,777,215. A simultaneous request and response leave the
balance unchanged, including at the maximum. The Python model still
uses unbounded integers.

### O46 — Event count and balance overflow (resolved by D48)

Decide what happens when a net increment would exceed 16,777,215.
A lost increment makes subsequent balance checks unreliable until
the next transaction boundary or restart.

### D48 — Saturate and report overflow

Selected option B. A net increment beyond 16,777,215 flags an overflow
violation and locks the affected count or balance at the maximum until
its transaction boundary or restart. Apply the slot's configured halt
or continue action. The Python model still needs bounded counters.

### O47 — Simultaneous failure reporting (resolved by D49)

Choose what to retain when multiple slots fail on the first failing
cycle. The Python model exposes all failures that cycle, selects the
lowest slot as primary and honors any slot requesting a halt.

### D49 — First-failure slot mask

Selected option B. Latch a four-bit mask on the first failing cycle.
Bit i identifies slot i. Keep the lowest numbered failing slot as
primary and honor any failing slot's halt request. Later failures
cannot overwrite the mask or timestamp. The Python model exposes
per-cycle failures but does not yet retain the mask.

### O48 — Frozen trace readback order (resolved by D50)

Choose whether the host or ASIC converts circular SRAM addresses to
chronological order. Physical-order readback needs the oldest valid
address and a valid count covering 0 through 256. Preserve timing
metadata to align the trace with the first failure.

### D50 — Python reconstructs trace order

Selected option B. Expose frozen SRAM in physical address order with
an 8-bit oldest-entry address and 9-bit valid count (0–256). Python
reads logical entry i at (oldest + i) modulo 256. The reference model
currently returns chronological entries.

### O49 — Timing anchor after wraparound (resolved by D51)

The model reads each evicted entry to update the oldest baseline.
Alternatively, latch the newest entry timestamp and let Python work
backward using the retained deltas. The first word's value XOR mask
recovers its preceding pin state. Empty traces need a separate initial
sample. Keep the first failure timestamp independent of pin activity.

### D51 — Newest entry timestamp

Selected option B. Save the run cycle on each trace write, including
timing extensions. Python subtracts each entry's delta to find the
preceding timestamp. Keep the initial sample for empty traces and the
first failure timestamp independently. The model still maintains the
oldest baseline for verification.

### O50 — Run timestamp width (resolved by D52)

Choose a common width for the run counter, newest trace timestamp and
first failure timestamp. This is independent of D18's 16-bit deltas
and D46's per-rule deadlines. Define rollover handling before RTL.

### D52 — 40-bit run timestamps

Selected option B. Use 40 bits for the run counter, newest trace entry
timestamp and first failure timestamp. At 50 MHz each tick is 20 ns
and the counter wraps after about 6.11 hours. The Python model still
uses unbounded timestamps.

### O51 — Timestamp rollover policy (resolved by D53)

Choose whether to continue with a sticky rollover flag, stop at the
limit or count wraps separately. A flag alone cannot recover the total
number of wraps. Python can reconstruct relative timing across a wrap
by subtracting deltas modulo 2^40.

### D53 — Continue through timestamp rollover

Selected option B. Wrap the 40-bit run counter to zero without halting
or freezing capture. Latch a host-readable rollover flag until reset
or restart. Python uses modulo 2^40 arithmetic to reconstruct relative
trace timing. The flag does not count wraps.

### O52 — Post-trigger timeout width (resolved by D54)

Choose the maximum time capture can continue after a failure when
the requested transition count is not reached. Each 65,535 idle
cycles consumes a trace entry. Even a silent bus can eventually
displace all pre-trigger history.

### D54 — 24-bit post-trigger timeout

Selected option C. Configure 1 through 16,777,215 cycles after the
trigger (20 ns to 335.5443 ms at 50 MHz). The timeout continues even
if the FSM halts. The model does not yet enforce the upper bound.

### O53 — Protecting pre-trigger history (resolved by D55)

At maximum timeout, 256 timing extensions can fill the entire ring
even without pin transitions. Decide whether to count only transitions
as in the model, count all post-trigger writes, or add a separate
write limit alongside the transition count.

### D55 — Count every post-trigger write

Selected option B. After the trigger edge, each stored word consumes
one post-trigger slot, including timing extensions. This supersedes
O36's transition-only quota. The timeout can still freeze capture earlier.
A limit of 64 preserves the newest 192 history entries when the ring
was full at the trigger.

### O54 — Host SPI clocking (resolved by D56)

Choose between sampling the host SPI signals with the core clock and
clocking a separate serial interface directly from host SCLK. Verify
host timing and readback latency independently of protocol emulation.

### D56 — Oversample host SPI in the core clock domain

Selected option A. Synchronize host inputs and detect SCLK edges using
the 50 MHz core clock. Verify MISO timing, clock duty cycle and chip
select margins before specifying a maximum host SCLK. The 5 MHz example
is illustrative. This choice does not constrain emulated SPI modes.

### O55 — Host SPI mode support (resolved by D57)

Choose a fixed SPI mode for the host controller or support multiple
modes. This interface is separate from the programmable protocol pins.

### D57 — Fixed host SPI Mode 0

Selected option A. Use CPOL=0 and CPHA=0 for the host port. SCLK
idles low. Sample MOSI on rising edges and update MISO on falling
edges. Present the first response bit before its sampling edge.
Emulated SPI remains independently programmable.

### O56 — Host SPI transfer length (resolved by D58)

Choose one 32-bit word per transaction or auto-incrementing transfers
for program loading and frozen trace readback. Each bank holds 256
words. Control and status registers can remain single-word accesses.

### D58 — Auto-incrementing SPI memory bursts

Selected option B. Send one command and starting word address for a
program load or frozen trace read. Increment the address after each
complete 32-bit word. Existing D43 access restrictions still apply.

### O57 — Burst termination (resolved by D59)

Choose whether chip-select release alone ends the transfer or the
header also declares its length. Prevent writes from wrapping past
word 255 and discard any incomplete final word.

### D59 — Chip-select termination

Selected option A. Deasserting CS ends the SPI burst. No length field
is required. Retain complete writes, discard any incomplete final word
and prevent address wraparound beyond word 255.

### O58 — Program validity after loading (bounds resolved by D60)

D39 requires execution bounds. D59 supplies no intended program length.
Choose how to mark a complete program as runnable after one or more
bursts and prevent execution of stale or unwritten words.

### D60 — Track contiguous program writes

Selected option B. Track the number of consecutive complete words
loaded from address zero in a 9-bit count (0–256). A new load at
zero invalidates the old range. Only a complete write at the next
expected address extends the range. Execution requires PC < count.
This establishes bounds without detecting a truncated upload.

### O59 — Starting a partially loaded program (resolved by D61)

Decide whether START alone authorizes the tracked range or also
checks the host's expected total word count. This is separate from
SPI burst framing and allows uploads across several bursts.

### D61 — Validate program length on START

Selected option B. START supplies an expected word count from 1 to 256.
Reject START before execution if the count is invalid or differs from
D60's tracked count. This checks upload length only, not word contents.

### O60 — Stopping a stalled program (resolved by D62)

D44 freezes capture without stopping the FSM. Decide whether the host
can stop a program in WAIT or a loop while preserving evidence and the
loaded program for inspection or restart.

### D62 — Manual SPI STOP

Selected option B. STOP halts execution under D24, including during
WAIT or a loop. Preserve the program, configuration and diagnostics.
Apply D44 to capture: freeze rolling history on STOP and let an active
post-trigger window finish under D55 before readback.

### O61 — Comparison branch encoding (resolved by D63)

The Python model uses BRANCH source 13 for the saved comparison result,
with level 1 for mismatch and 0 for match. Decide whether to adopt
this encoding for RTL. WAIT remains limited to physical inputs 0–12.

### D63 — Comparison source for BRANCH

Selected option A. BRANCH source 13 tests the saved comparison result
with level 0 for match and 1 for mismatch. Sources 14 and 15 are
reserved. WAIT accepts only physical inputs 0–12. The decoder checks
source legality. The execution engine must fault if no valid result
exists when a comparison branch executes (D39).

### O62 — Standalone execution engine integration

The [engine contract](execution-engine.md) assumes one-cycle program
reads, two startup edges before Python cycle zero and pre-edge sample
and marker strobes. Confirm SRAM and receiver timing during integration.
The host must supply validated configuration and lengths. The physical
top remains capture-only.

### O34 and O62 — Receiver feedback verification

The receiver and execution engine match Python in the simulation harness
for an eighth-sample mismatch, next-instruction branching, CLEAR_RX and
skipped comparisons. D45 supplies partial-byte recovery. The monitor
must consume the combinational mismatch event on the sample edge.
Confirm timing of this path after integrating the assertion RTL.

## Integrated pre-synthesis RTL

### D64 — Host and memory implementation choices

The [host contract](host.md) defines the register map, SPI commands and
status packing used by this revision. Use two single-port inferred
256 × 32 banks with registered reads and a held output when disabled.
Replay reuses the program bank. Python edits captured words before
upload. The replay baseline is presented one edge before the first
possible data change. The final value is held for one cycle unless
hold-last is configured. Zero delta causes a replay fault.

### D65 — Integrated timing and priorities

The monitor, capture and execution paths share the synchronized pin
sample. The assertion engine uses inclusive deadlines, boundary events
before clearing, and D49 priority. The first failure has priority over
manual or normal freeze. STOP and normal termination freeze an untriggered
trace. Execution can continue after manual freeze. The timestamp starts
at the first active cycle. Trigger output is registered for one cycle.
The RTL implements D41–D63. The standalone Python executor takes already
synchronized inputs and uses unbounded absolute cycle indices. Its trace
and assertion models now include normal freeze, bounded counters and
first-failure masks. Host readback handles 40-bit modulo time.

### O63 — Physical implementation checks (SRAM binding resolved by D66)

No memory macros have been selected. Confirm that both banks map to
suitable CMOS5L memories, including read latency and disabled output
behavior. Check synchronizer placement, host SPI margins, integrated
50 MHz timing, power and 8×4 fit. Pre-synthesis verification provides
no evidence of closure on those items.

### D66 — Bind `2 × RM_IHPSG13_1P_256x32_c2_bm_bist` SRAM macros

Selected `RM_IHPSG13_1P_256x32_c2_bm_bist` (416.64 × 118.78 µm each,
49,488.5 µm² each) for both `program_bank` and `trace_bank`. In
`IHP-Open-PDK`, `sg13cmos5l_sram` symlinks directly to `sg13g2_sram`.
Verified in the upstream behavioral model that `A_DOUT` holds its
previous value when `A_MEN=0` or `A_WEN=1, A_REN=0`, matching the
existing `event_buffer` contract without extra holding registers.
`A_DLY` is tied to `1'b1` (checked by the upstream simulation wrapper)
and all `A_BIST_*` inputs are tied low. Slow-corner (`1.08 V, 125 °C`)
`A_CLK → A_DOUT` is 5.13–5.44 ns, leaving ~14.6 ns of logic budget
at 50 MHz.

Physical integration follows `TinyTapeout/ttihp-cmos5l-sram-example`
using `librelane_plugin_sram_pdn.py`, `odb_stripes.py`
(`Project.ExtendPowerStripes`), `src/pdn_cfg.tcl`, and `src/sram_bb.v`.
Both macros sit along the bottom edge with `FS` orientation at
`[3.36, 3.78]` and `[452.96, 3.78]` (`10 × 44.96 µm` pitch), aligning
their 11.24 µm `VDD!`/`VDDARRAY!`/`VSS!` Metal4 columns to
`PDN_VPITCH=44.96`, `PDN_VWIDTH=2.1`, `PDN_VSPACING=3.52`, and
`PDN_VOFFSET=6.15`. RTL and gate-level simulations use the Apache-2.0
upstream models in `test/sram_model/` with `-DFUNCTIONAL -DSIM`.
Full GDS, LVS, KLayout DRC, IR drop connectivity, precheck, STA timing
closure, and gate-level simulation remain pending a `ttihp27a` run.

### D67 — Clear `validated` when `cfg[0][7]` (replay mode) changes

Writing register `0` with a different `use_replay` bit (`wdata[7] != cfg[0][7]`)
while idle now clears `validated`, blocking `RESTART` until the host either
reloads `program_bank` or explicitly issues `START` with the expected length.
Changing other configuration fields keeps `validated` asserted so parameter
sweeps can still use `RESTART`.

### D68 — Suppress `replay_engine.executing` on `stop`

Match `execution_engine`: drive `executing = state == RUN && rst_n && !start && !stop`
and compute `finishing` directly from `state == RUN`. On a `stop` edge during
replay, `tick` stays low so `assertion_engine` cannot trigger and `timestamp`
does not advance, while `capture_tick` still freezes an untriggered trace.
