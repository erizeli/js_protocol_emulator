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
