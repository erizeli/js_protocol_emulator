# Protocol Emulator ASIC — engineering handoff

**Snapshot reviewed 2027-01-02 UTC. Branch `ayush`, HEAD `341ec66`, substantial local changes. Stage: integrated RTL, pre-synthesis.**

## 1. Start here before migrating

**Open or transfer the entire working tree. A clone, patch from `git diff` alone, or archive of HEAD will lose the integrated design.** The repository is the inner `js_protocol_emulator/` directory, inside `protocol_emulator/` on the original machine. Before this documentation task there were 21 modified tracked files and 21 untracked files. This handoff and the AGENTS update add two more paths to that status. Never discard, stash, stage or publish the user's work as a side effect of migration.

1. Read [AGENTS.md](AGENTS.md), then run the read-only checks below. Check for hidden `.github/` and Git metadata. Rebuild the local virtual environment on a different machine.
2. Verify [execution_engine.sv](src/execution_engine.sv), [receiver.sv](src/receiver.sv), [host.md](docs/host.md) and [test_tt_protocol.py](verification/integration/test_tt_protocol.py) made the move. All four are absent from HEAD. Ensure the top contains `program_bank` and `trace_bank`.
3. Run the preflight in §6. The last requested engineering checkpoint was **before synthesis**. No integrated synthesis, physical run, commit or push was performed for this handoff. A push automatically starts more than simulation.

```sh
git rev-parse --show-toplevel
git status --short --branch
git ls-files --others --exclude-standard
git log --all --oneline --decorate
```

### Local Git evidence

Origin is [erizeli/js_protocol_emulator](https://github.com/erizeli/js_protocol_emulator). Local remote-tracking refs were inspected without fetching. No claim about newer remote commits, unpushed teammate work, public visibility or current CI status.

| Commit | What it establishes |
| --- | --- |
| `8bd586e` · Oct 11, 2026 | Initial capture RTL, cocotb and decision records |
| `be4623b` · Nov 7 | Documentation update titled “first push”. Local main and origin/main point here |
| `12c4599` · Dec 21 | Explicit package references fixed early Yosys import trouble. Tiny Tapeout capture-only integration. The log records a [passing physical run](https://github.com/erizeli/js_protocol_emulator/actions/runs/50982640119) for that prototype only |
| `341ec66` · Dec 27 | Python reference model, protocol experiments, decoder RTL and tests. Local ayush and origin/ayush point here |
| Working tree | Sequencer, receiver, monitor, synchronized inputs, host SPI, memories, replay, trace, full pinout, tests and docs. This is the design described below |

## 2. Purpose, people and competition

Build a reprogrammable digital protocol instrument. Python assembles timed pin actions and response checks. Silicon executes those actions at predictable cycles, monitors traffic even while waiting, triggers external equipment and preserves evidence around a failure. A user can retrieve, edit and replay a failing waveform or run an adaptive response program. Passive observation, active stimulus and concurrent debugging are programming patterns. Only raw replay has a separate datapath mode.

Ayush's robotics debugging and post-silicon work motivated this. An FPGA reconstructed words before the host saw them, obscuring whether extra words originated at the pins. A reset probe changed failure rates. Moving a simultaneous switching pattern by one DDR beat changed the response. Practical demonstrations should vary sampling offset, inject delays or extra clocks, log the first violation and show pre/post history. These are motivating observations, not established root causes. The chip cannot measure analog loading, guarantee detection of narrow glitches or acquire an entire 16-bit source-synchronous DDR bus at speed.

**Ownership.** Ayush Kulkarni authored all four visible commits and used `ayush` for independent design and verification. A teammate was reportedly exploring an event buffer. No separate implementation or agreed ownership map is visible in the inspected refs. The professor suggested LUT FSMs, CGRAs and run-length encoding. Those were design ideas, not assigned deliverables. A shared Google Docs work log was mentioned. Its contents, roster, other branches, submission owner and any private assignments are unverified. Confirm before merging overlapping work. Suggested division for the remaining work is physical integration, host tooling and demos, independent verification and submission coordination. These roles are unassigned.

### Organizer requirements

[Jane Street competition announcement and FAQ](https://blog.janestreet.com/protocol-emulator-asic-competition/) checked for this handoff. Cross-check the team's actual submission email before release.

- **Deadline January 18, 2027 at 11:59 pm AoE**, equivalent to January 19 at 11:59 UTC or 3:59 am Pacific. One entry per team. The organizer now says the form was emailed to registrants. Receipt and submission are unconfirmed. Contact asic-competition@janestreet.com if missing.
- Tiny Tapeout IHP 130 nm CMOS5L, maximum 8×4 tiles. Project targets the full allocation. Use the IHP template and `ttihp27a` flow. March 2027 is the planned shuttle, subject to schedule. No fixed speed requirement. Reset to a known state and reload after deselection.
- Demonstrate post-fabrication programmability. UART, SPI and I²C are the starting examples. Additional modes, roles, concurrency, USB, Ethernet, CAN, JTAG or SWD are potential extensions. Do not advertise unsupported protocols. FPGA testing and video are optional.
- Submit a public open-source repository with RTL, tests, passing Tiny Tapeout GDS and precheck, architecture and ISA documentation, usable software tooling and example programs, plus a verification write-up explaining AI use. Gate-level simulation is strongly recommended. Explain dependencies such as pull-ups, transceivers and level shifting.
- Flexibility, debugging capabilities, verification quality and clear documentation matter. No measured novelty advantage over other entrants has been established. The competitor links in [decisions.md](docs/decisions.md) are historical research.

## 3. Source map and architecture

The production hierarchy is rooted at [tt_um_erizeli_protocol_emulator.sv](src/tt_um_erizeli_protocol_emulator.sv). The source lists in [info.yaml](info.yaml), [test/Makefile](test/Makefile) and [verification/Makefile](verification/Makefile) currently describe the same ten files.

```text
Host SPI → pin_frontend → spi_host → top configuration, load and command logic
                                           ↓
                              program_bank (256 × 32)
                               ↙                   ↘
       execution_engine + instruction_decoder     replay_engine
                   ↓ samples           ↘          ↙
                receiver           selected pin drivers → UIO, stimulus
                   ↓ comparison → result feedback to execution_engine
synchronized inputs + markers + byte/mismatch → assertion_engine
                                         ↙ halt     ↓ trigger → UO7
synchronized inputs → trace_capture → trace_bank (256 × 32) → SPI readback
```

| File in src/ | Responsibility and state |
| --- | --- |
| [pin_frontend.sv](src/pin_frontend.sv) | Two stages for 13 observable signals plus three SPI inputs. CS initializes high. No bypass |
| [spi_host.sv](src/spi_host.sv) | Oversampled Mode 0 target. CS resets transaction state. Header, bit counter, shift registers, address and exhausted flag implement framing |
| [event_buffer.sv](src/event_buffer.sv) | Two instances of a single-port inferred synchronous array. Read result holds when disabled or writing. No memory reset |
| [instruction_decoder.sv](src/instruction_decoder.sv) | Combinational fields and illegal flag. No runtime or program-length knowledge |
| [execution_engine.sv](src/execution_engine.sv) | IDLE → PRIME → RUN → HALTED. PC, timing, prefetch, transfer redirect, saved comparison, output registers, STOP, fault handling |
| [receiver.sv](src/receiver.sv) | Single 8-bit serial stream, three-bit sample count, bit order, masked comparison and feedback |
| [assertion_engine.sv](src/assertion_engine.sv) | Four parallel slots, event detection, deadline/count/balance logic, first failure and halt requests |
| [trace_capture.sv](src/trace_capture.sv) | Baseline, rolling writes, post-trigger window, metadata and freeze. Storage is external to this module |
| [replay_engine.sv](src/replay_engine.sv) | IDLE → PRIME → RUN → DONE. Reuses the program bank for masked, timed waveform output |
| Top | Routes banks and pins, 24 configuration words, contiguous length validation, command acceptance, run time and status readback |

Other directories and files:

- [verification/model/](verification/model/) contains the Python ISA, interpreter, digital pin resolution, receive logic, assertions, capture and host helpers. [verification/unit/](verification/unit/) contains unittest and cocotb tests. [verification/integration/](verification/integration/) contains peer simulations and RTL harnesses.
- [test/](test/) is the Tiny Tapeout RTL/gate-level runner. [src/config.json](src/config.json) specifies the 20 ns core clock, 60% placement target and physical defaults. No macro views or placements are defined there.
- [docs/](docs/) contains [instruction examples](docs/instructions.md), [execution timing](docs/execution-engine.md), [assertions](docs/assertions.md), [trace](docs/trace.md), [host map](docs/host.md), [datasheet](docs/info.md) and the [decision history](docs/decisions.md). [instruction-model.svg](docs/instruction-model.svg) illustrates the Python execution slice.
- [src/capture_engine.sv](src/capture_engine.sv), [event_pkg.sv](src/event_pkg.sv) and [legacy_capture.sv](verification/integration/legacy_capture.sv) preserve the old two-pin ready/valid prototype. They are excluded from the production top. No extra event processor or FIFO is missing from that hierarchy.

### Pin and host interface

| Physical signals | Current mapping |
| --- | --- |
| UI0, UI1, UI2 | Host MOSI, SCLK, active-low CS |
| UI3–7 | Monitor IDs 8–12 |
| UIO0–7 | Protocol IDs 0–7, individual value and active-high output enable |
| UO0 | Dedicated MISO, drives zero when inactive. Avoid shared MISO contention |
| UO1–6 | Six dedicated stimulus outputs. They cannot be released |
| UO7 | First failure pulse, registered for one core cycle |

All state uses the core clock. The design targets 50 MHz (20 ns). Reset is synchronous active-low with `reset_n = rst_n && ena`; the top also gates OE and dedicated outputs immediately. SRAM contents become invalid through length/count resets. A two-stage synchronizer reduces propagation of metastability. Short pulses can vanish, independent inputs can skew and loopback has delay. Digital simulation does not establish pad performance, clock jitter or CDC reliability.

Host words are MSB first. Under one CS assertion send an 8-bit command, 8-bit address and 32-bit data words. Reads clock dummy MOSI bits. The tests use six core clocks per half period, approximately 4.17 MHz host SCLK. This is a test setting. Host mode and emulated SPI are separate.

- Commands in hex are 01 register write, 81 register read, 02 program/replay load and 82 frozen trace read. Bursts auto-increment through FF and discard incomplete final words. A complete load at zero replaces the old valid range. Subsequent writes must append at the current length.
- Registers 00–07 select output/receive/replay settings, four pin and offset pairs, expected byte/mask, trace inputs, post quota, timeout and replay baseline/OE. Registers 08–17 store four descriptors. Status 80–86 reports run, fault, receive, trace and timestamps. See [host.md](docs/host.md) for exact bit positions and [host.py](verification/model/host.py) for packing and ring reconstruction.
- Write FF with `(length << 8) | 1` to START, 2 to RESTART a validated load, 3 to STOP or 4 to FREEZE. Length is 1–256 words, tracked in nine bits. Busy blocks launch and config/program writes. Read status during execution. Read trace only when frozen. STOP halts the program. FREEZE leaves it running. Read evidence before the next launch clears it.
- Distinguish halted, frozen and busy. The controller releases busy once execution is done and tracing has frozen. An assertion halt can leave capture active. A normal end freezes rolling capture. A previously triggered window continues until its own end condition. Run timestamps count enabled monitor ticks, not arbitrary host idle time.

### Instruction and timing contract

One 32-bit word per instruction, opcode [31:29]. Reserved fields must be zero. See [Python codec](verification/model/instructions.py) and [RTL decoder](src/instruction_decoder.sv). The user-facing hold is the encoded value plus one.

| Opcode | Operation | Operands and behavior |
| --- | --- | --- |
| 000 | HALT | Stop and apply the output policy |
| 001 | DRIVE | Bank [28], mask [27:20], value [19:12], hold−1 [11:0]. Update selected latches at entry for 1–4096 clocks |
| 010 | OE | Same layout, bank 0 only. Masked 1 drives and 0 releases |
| 011 | WAIT | Input [28:25] and level [24]. Advance after the first matching sample, including entry. No intrinsic timeout |
| 100 | BRANCH | Same fields plus absolute target [7:0]. Source 13 tests saved comparison, level 1 mismatch or 0 match. Sources 14–15 illegal |
| 101 | JUMP | Absolute target [7:0] |
| 110 | MARK | Marker ID [7:0] for one cycle |
| 111 | DRIVE_SAMPLE | DRIVE layout through bit 12. Slot [11:10], CLEAR_RX [9], COMPARE [8], hold−1 [7:0] for 1–256 clocks |

Bank 0 selects eight bidirectional latches. Bank 1 uses the low six mask/value bits for stimulus. Preload before enabling. For open drain, preload zero and vary OE with external pull-ups. A zero mask is a delay or sample-only action. A slot's pin must be 0–12 and offset strictly less than hold. Offset zero observes the input before that edge's output update.

At accepted start T the engine requests word 0. T+1 primes the current word. T+2 is execution cycle 0. A single lookahead register saves the sequential response during a hold or WAIT. Immediate advances bypass it. A transfer evaluates once and takes two cycles even on fall-through. Wrong-path reads are discarded. Do not insert new fetch bubbles into timed code. Memory must support one request per cycle with one-cycle latency.

STOP suppresses the executing instruction. Assertion halt commits the current action before halt policy. Default halt releases UIO and selects configured idle stimulus. Hold-last retains output values and enables. A fault suppresses the offending action. Codes 1–5 in the engine cover length, encoding, bounds, unavailable comparison and invalid slot. The top rejects mismatched START lengths before they reach the engine. See §5 for differences from Python.

### Receive, monitor and trace

Each sample strobe shifts one bit, across any selected slot. CLEAR_RX discards a partial byte before accepting the current bit. Choose MSB or LSB first per run. Every eighth sample produces a byte. Automatic mode checks each byte. Explicit mode only checks if COMPARE is set on the eighth sample. A mismatch means `((byte ^ expected) & mask) != 0`. The monitor sees byte and mismatch on that edge. Registered feedback can drive the next BRANCH. Skipping a check preserves the previous result. Exclude framing and ACK bits deliberately.

Four slots observe the same synchronized pins, markers, assembled bytes and mismatch pulses. A pattern event means entry into a masked value, not every cycle at that level. The first pin sample establishes history. Each slot uses one 24-bit counter, one mode and a configurable halt action.

- Deadline accepts a response through the last permitted cycle inclusive. One pending request per slot. Ignore or report overlaps without restarting. A simultaneous response can retire the old request and accept a new one.
- Count flags excess immediately and shortage at an explicit boundary. Balance tracks outstanding requests, reports uncredited responses and checks missing responses at a boundary. Silence needs a deadline. Boundary checks include that edge. Overflow saturates and locks until boundary or restart.
- First failure records a four-bit mask, lowest numbered primary slot, reason and 40-bit timestamp. Any failing halt-enabled slot may stop execution. Later failures do not overwrite first metadata. No automatic fail merely because a mismatch occurred unless a rule consumes it.

Trace selects eight channel positions from 13 observable inputs. First tick establishes a baseline. Each word is `{delta[15:0], changed_mask[7:0], full_value[7:0]}`. Simultaneous pin changes share a word. Unchanged runs of 65,535 cycles emit zero-mask timing extensions. Trigger-edge writes belong to history. All subsequent words, including extensions, count toward the 0–256 quota. Timeout is 1–16,777,215 ticks. Freeze includes the final edge. Reset defaults of zero post words and one timeout tick require explicit setup for useful post history.

Read physical SRAM order, rotate by the oldest address and valid count, then subtract deltas backward from the newest timestamp modulo 2^40. At 50 MHz, time wraps in about 6.1 hours. A sticky bit indicates at least one wrap. For a wrapped trace, recover the preceding level from the oldest value XOR mask. Edit or remap channels in Python. Upload chronological words to the program bank in replay mode, set baseline and fixed OE, then launch. Delta 1 supports consecutive edge changes. Delta 0 faults. Final value lasts one cycle unless held. Reload the instruction program afterward.

## 4. Why the design looks this way

Use decision IDs in [docs/decisions.md](docs/decisions.md) to recover rationale. Older open items are historical. The following summarizes the choices that would be expensive to reverse.

| Decisions | Choice and engineering trade-off |
| --- | --- |
| D01–08 | Prove deterministic delta capture in a tiny independent slice before adding storage. Run-length encoding inspired the transition format. It saves space on quiet buses, but dense traffic consumes a word per cycle |
| D09–11, D16, D19–21 | Timed programmable sequencer plus independent monitor. More logic than sharing one instruction stream, but rules still run during waits. Fixed UART/SPI/I²C engines would limit new protocols. LUT FSM and CGRA concepts were explored, not implemented |
| D12–18, D27 | Separate 1 KiB banks permit simultaneous fetch and trace writes without shared arbitration. Select eight trace channels to fit 32-bit entries. Keep all 13 available to the monitor. Pre/post history trades depth against context |
| D22–26, D46–49 | Four simple configurable condition/action rules rather than an instruction stream per checker. Reuse 24-bit counters across modes. Favor fail-visible saturation over wrap and a first-failure mask over a full diagnostic log per slot |
| D28–38, D45, D63 | Timed sampling avoids extra instructions. Four configurable pin/offset pairs preserve an 8-bit hold. A shared shift register and byte mask enable immediate reactions at lower cost than dedicated decoders. One active byte stream and expected value limit parallel decoding |
| D39–44, D60–62 | Hardware validation, prefetch and software restart support repeatable trials. Sequential loading plus START length avoids a 256-bit validity bitmap. It detects truncation, not content corruption. Two-stage synchronization adds latency but avoids an asynchronous bypass |
| D50–55 | Host-side reordering and a newest-time anchor avoid reading evicted words. A 40-bit rollover flag saves logic over tracking epochs. Counting extensions protects history during long stalls |
| D56–59, D64–65 | Oversample a fixed Mode 0 host in one clock domain. Bursts amortize overhead. CS termination avoids a length field. Reusing program storage for replay saves a third bank. Host register packing and replay details are implementation choices, not external standards |

## 5. Status, discrepancies and risks

**Implemented and simulated** in this working tree are the production hierarchy above, Python reference components, encoded protocol examples, digital fault injection, SPI configuration, host-mediated edit/replay and status readback. The integrated top is materially different from the last pushed design.

**Partial or missing** are technology RAM binding, full-chip timing/area/power results, production host transport and packaged examples, formal or measured coverage, physical bench validation and the final submission package. The Python encoder, descriptor helper and cocotb SPI driver are useful building blocks. There is no demonstrated board-ready loader or general protocol compiler. There is no automated real-world diagnosis, standalone analog glitch detector, general DDR capture, or hardware fault injector. Faults in tests come from peers, program changes or imposed timing.

**Review findings below come from source inspection.** Treat untested combinations as risks until reproduced. None is a known failing preflight test.

1. **Start rejection versus engine faults.** Top-level `start` already checks length and passes `length` to both engine length ports. A bad host START sets rejected status bit 7. Do not expect standalone engine fault 1 over SPI for that case. A complete first write to address zero invalidates the old range, but an interrupted first word leaves the old program intact. Test interrupted replacements and stale retries.
2. **Mode changes after validation.** The top clears `validated` on accepted program writes, not on configuration writes. Changing register 00 bit 7 while idle then issuing RESTART can reinterpret the same 32-bit words as instructions or events. Decide whether to invalidate on mode change. Until resolved, explicitly reload before switching. Keep outputs released while changing attached devices.
3. **Capture and monitor have different lifetimes.** Manual freeze during execution stops trace writes. A subsequent assertion can update the first mask/time and pulse the output while trace-triggered remains false. Do not associate that later failure with already-frozen evidence. Read the mask and freeze reason separately. Check manual freeze, STOP, threshold and timeout collisions.
4. **Capture observability.** The initial sample register remains the run baseline after wrap. The Python trace's moving base is different. The hardware has no host-visible freeze timestamp or explicit trailing idle duration. Host readback can reconstruct event spacing but not guarantee exact replay of silence after the last event. Trace includes values, not OE transitions. Open-drain direction changes generally need a timed program rather than raw replay with a fixed OE.
5. **Model boundaries.** Python rejects malformed programs at load, raises exceptions on selected floating/contested inputs and models ideal pin resolution. Hardware checks words on execution, has no digital unknown detector, and samples through real synchronizers. The standalone Python model accepts already sampled levels. Its timestamps are unbounded, and it does not emulate the entire host controller. Python can step the monitor after halt with no trigger. The integrated top gates it to execution and active post-trigger collection. Compare equivalent ticks only.
6. **Host validation is selective.** Hardware checks post quota, timeout and nonzero enabled deadlines. Check reserved bits, disabled sources, duplicate/unused channel IDs and configuration readback in software. Pins 13–15 on the trace mux read zero. Use F as documented padding. The Python trace helper expects distinct real channels. A dedicated MISO connection is necessary because MISO drives low when inactive.
7. **Physical timing is open.** Critical candidates include SRAM read through decode and next-address generation, receiver comparison through monitor/halt, high-fanout config, wide pin muxes, 40-bit increments and SPI shift/readback. Verify target-library behavior before changing timing. No SRAM macro or post-route proof exists for the integrated working tree.

### Documentation precedence

- For current behavior inspect the actual working tree and tests first. For intended behavior use the latest accepted decisions, then the current detailed contracts. Surface discrepancies rather than silently changing either side.
- [mvp-contract.md](docs/mvp-contract.md), D05–07, the old two-pin diagram and the original capture-only test describe the prototype. The old `capture_replay_tb.sv` is a comment directing readers to `tt_tb.v`. Actual pin-level replay is in `test_tt_protocol.py`.
- D08 and the October email's 6×4 assumption, wildcard-import issue, placeholder claims and old form status are superseded. Later log entries supersede earlier claims that bit 9 is reserved, counters are unbounded, normal completion never freezes or extensions do not count. O63 remains important.
- [instructions.md](docs/instructions.md) includes a worked I²C **write**. The automated peer demonstration performs a **read**. The README's SPI delay sweep uses the isolated model. Do not transfer its sample margin directly to the synchronized chip.
- `LICENSE.tinytapeout` records template attribution. The team must confirm the intended license for its original work. No separate project-wide license or release approval was established in this review.

## 6. Environment and verification

### Reproduce the baseline

The review machine had GNU Make 3.81, Icarus 12.0, Verilator 5.042, Yosys 0.58, Python 3.9.6 in `.venv` and cocotb 2.0.1. [verification/requirements.txt](verification/requirements.txt) pins cocotb. [test/requirements.txt](test/requirements.txt) includes it. CI uses Python 3.11 on Ubuntu 26.04. Prefer Python 3.11 on a new machine. The original system default was Python 3.14, outside the documented range. Activate the venv so plain `python3` and Make use the intended interpreter. [cocotb.mk](verification/cocotb.mk) prefers the repo-local environment. Use a Unix-like shell, Make and the simulator executables on PATH.

```sh
# From js_protocol_emulator, in a fresh environment
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install -r verification/requirements.txt
make -C verification help
make -C verification preflight
```

**Reverified during this handoff** from a temporary copy of all tracked and nonignored untracked source files with the existing venv. Preflight passed **72 Python tests and 38 cocotb tests**, Verilator `-Wall` lint and Yosys SystemVerilog read plus hierarchy check. No failures or skips observed. No synthesis was run. These counts describe the local snapshot, not remote CI, exhaustive coverage or sign-off. Most test names refer to multiple vectors. The earlier overflow test timescale failure was corrected in the current Makefile.

| Command from repo root | Tests and purpose |
| --- | --- |
| `make -C verification model` | 72 Python tests including protocol and physical-order readback helpers |
| `make -C verification protocols` | 13-test subset of model. UART missing reply, framing and data errors, SPI extra clock, data corruption and 25 offsets, I²C NACK, delay boundary, corrupt data and stuck clock |
| `make -C verification decoder engine` | 2 decoder tests with 4,472 words and 6 engine tests including 12 randomized programs, SRAM lookahead, pin timing, bounds and control |
| `make -C verification receiver` | 4 standalone tests plus 2 closed-loop tests using [engine_receiver_tb.sv](verification/integration/engine_receiver_tb.sv). All byte values in both orders, all masks, explicit/automatic comparisons, partial recovery and immediate branch |
| `make -C verification assertions overflow` | 2 slot tests and 1 reduced three-bit saturation test. Includes simultaneous failures, overlap and randomized events |
| `make -C verification trace replay bank frontend host` | 2 trace tests and one each for replay, single-port bank, synchronizers and SPI. Includes 65,535-cycle extension and wrap |
| `make -C verification` and `make -C verification legacy` | 6 legacy capture tests plus 1 old wrapper test. Default make does **not** test the integrated chip |
| `make -C test sim` | 8 integrated pin-level tests with [tt_tb.v](verification/integration/tt_tb.v) and [test_tt_protocol.py](verification/integration/test_tt_protocol.py) |
| `make -C verification lint elaborate` | Lint and hierarchy only. No netlist, cell count or timing report |

The pin suite exercises partial bursts, blocked writes, restart, freeze/stop, byte mismatch and simultaneous triggers, silence after halt, capture/edit/replay, full bank plus attempted 257th word, illegal instruction recovery, UART exchange, SPI extra-clock detection and stretched I²C read. Digital peers are shared with [protocols.py](verification/integration/protocols.py). The full Python fault matrix has not been replayed through RTL. Python tests alone do not establish RTL behavior.

Use `WAVES=1` on cocotb targets where supported. Inspect `verification/sim_build/<target>/results.xml`, `verification/results.xml`, `test/results.xml` and `test/tb.fst`. Generated files, venv and local tool output are ignored. After changing source manifests or simulator options use a fresh build directory to avoid stale elaboration.

### Later stages, outside the current checkpoint

- `make -C test synth` invokes generic Yosys synthesis and checks the production hierarchy. Inspect memory inference before interpreting flop count. An unmapped array can become thousands of flops and muxes. Report mapped results separately.
- [.github/workflows/test.yaml](.github/workflows/test.yaml) installs packages, runs models, RTL suites, selected block synthesis, generic top synthesis and pin tests. It differs from local preflight. [docs.yaml](.github/workflows/docs.yaml) generates the datasheet. [gds.yaml](.github/workflows/gds.yaml) uses Tiny Tapeout `ttihp27a` for GDS followed by precheck and gate-level testing on `ihp-sg13cmos5l`. All three have push and manual triggers.
- `make -C test GATES=yes` requires the generated `test/gate_level_netlist.v`, PDK_ROOT and compatible cell models. Add SRAM simulation views when macros are bound. Preserve [template](https://github.com/TinyTapeout/ttihp-verilog-template) attribution. No PDK installation, gate-level run or routed output for this integrated design was verified here.

## 7. Prioritized next work

| Priority | Work and exit evidence |
| --- | --- |
| P0 | Preserve the full tree and reproduce preflight on the destination machine. Confirm team branch ownership and the submission email. Get permission before publishing or launching the next stage |
| P0 | Resolve O63. Check actual CMOS5L macro dimensions, ports, power pins, enable polarity, registered output hold and one-read-per-clock behavior for both banks. Estimate floorplan before investing in extra features. Review the organizer FAQ's power-stripe guidance including ExtendPowerStripes. Keep LEF and GDS consistent |
| P0 | Once authorized, get a synthesis baseline, integrate memory views and constraints, then run the official flow early. Require evidence of 8×4 fit, powered macros, timing at the selected frequency, routing and passing GDS/precheck on the submission revision. Recalculate program timings if frequency changes |
| P1 | Add boundary regressions for mode-change RESTART, bad/truncated reloads, early STOP, active freeze collisions, metadata after wrap, 40-bit rollover, replay end and simultaneous faults. Verify synchronized latency and SPI phase margins, not just nominal digital clocks |
| P1 | Port all 13 protocol scenarios to pin-level RTL with independent trace decoding. Add assertion/coverage evidence for no out-of-range read, no stale speculative actions, halt output policy and post-trigger retention. Re-run meaningful cases with the final netlist. Formal proofs and FPGA work are optional |
| P1 | Package a reproducible assembler/loader and trace export workflow. Reuse the Python codec and host helper. Provide example words, expected traces and one controlled fault per protocol. Record external wiring, host board assumptions, limits and success criteria |
| P0 before submission | Confirm publication rights, license, authorship and one team submission. Prepare a concise design and verification report crediting AI assistance and independent checks. Link the exact reviewed revision and passing workflow evidence. Verify the form and submit before the cutoff |

Open questions for the team include whether to reject mode changes on RESTART, how to annotate history frozen before a later failure, whether replay needs per-event OE or a trailing hold, which SPI rate is defensible after routing, and who owns physical integration, tooling and release. Avoid expanding protocol scope until the required implementation fits.

## 8. Working agreement

Use [AGENTS.md](AGENTS.md) as the persistent workflow guide. Ayush prefers brief, high-level progress and one consequential decision at a time with a recommendation and clear trade-offs. Explain interfaces before edits. Keep a live record in [docs/decisions.md](docs/decisions.md), including implications, tests and unresolved assumptions. Preserve the Python model as a separately reasoned oracle. Keep code, docs, test expectations and manifests aligned when authorized to change functionality. This handoff itself changes documentation only.
