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
