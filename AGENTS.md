# Repository Guidelines

## Start here

Build a reprogrammable protocol emulator and debugging ASIC for Jane Street’s Tiny Tapeout IHP CMOS5L competition. Read [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) and [docs/decisions.md](docs/decisions.md). Check `git status -sb`, including untracked files, before editing. The integrated working tree may be newer than GitHub. Preserve local work and confirm the target branch. Commit, push or submit only when requested. A push starts physical workflows.

## Architecture and interfaces

- Follow [info.yaml](info.yaml) and the [production top](src/tt_um_erizeli_protocol_emulator.sv). The old two-pin capture path is a regression fixture.
- Keep generic, timed pin operations independent of protocol-specific Python programs. Preserve capture, host editing, deterministic replay and UART/SPI/I²C demonstrations.
- Use [host.md](docs/host.md), [instructions.md](docs/instructions.md) and [execution-engine.md](docs/execution-engine.md) for external contracts. Trace words pack delta, changed mask and full value into 16/8/8 bits.
- Explain proposed interface or timing changes before implementing them. Work on one architectural block at a time unless asked otherwise. Record accepted decisions, implications, superseded choices and open questions in the decision log.

## Coding conventions

Use portable synthesizable SystemVerilog in `src/` and simulation-only code in `verification/`. Follow local two-space RTL and four-space Python indentation. Use snake_case signals and modules, uppercase constants, synchronous active-low `rst_n`, nonblocking clocked assignments and explicit combinational defaults. Use ready/valid for stallable streams. Preserve fixed-cycle memory and sample contracts. Parameterize useful widths. Discuss area before adding large storage or datapaths. Keep technology bindings isolated.

## Verification

- Add standalone cocotb tests and Python model comparisons for new blocks. Preserve passing tests. Check cycle boundaries, reset, faults and independent capture/replay timing.
- Run `make -C verification preflight` for Python, RTL, lint and hierarchy checks. Use `make -C test sim` for integrated pins. Plain `make -C verification` tests legacy capture.
- Keep source lists in `info.yaml`, `test/Makefile` and `verification/Makefile` synchronized. Report commands, failures and assumptions. Distinguish simulation, synthesis and physical sign-off.

## Collaboration

Keep updates short. Present consequential choices individually with a recommendation and trade-offs. Document AI contributions and independent verification for the submission.
