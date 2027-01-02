# Host programming contract

Use the [pin map](../info.yaml) and a 50 MHz core clock. Keep CS high and
SCLK low during reset. The host uses SPI Mode 0, MSB first. All host inputs
and protocol pins pass through two sampling stages. Simulation uses six
core cycles per half-clock, with six cycles of idle time between frames.
Maximum SPI frequency and external setup and hold margins remain unverified.

Send one command byte and one address byte under active-low CS. Each
following word is 32 bits, most significant byte first. Clock zeros on MOSI
during reads. MISO drives zero when inactive. Use a dedicated connection.
Commands and register addresses below are hexadecimal.

| Command | Access |
| --- | --- |
| 01 | Write one configuration or control word |
| 81 | Read one register |
| 02 | Load consecutive program or replay words |
| 82 | Read frozen trace words in physical SRAM order |

Release CS to end a burst. Complete words commit individually. Partial words
are discarded. Bursts stop at address FF. Starting a write at address 00
replaces the old program. Append at the tracked length without gaps. Loads
and configuration writes require busy low. Status reads are always allowed.
Unreadable trace words return zero. Poll frozen before reading a trace.

## Configuration registers

| Address | Contents |
| --- | --- |
| 00 | Idle stimulus [5:0], hold last [6], replay [7], LSB first [8], automatic comparison [9] |
| 01 | Four 4-bit receive pin IDs, slot 0 first in low bits. Defaults to F for unused |
| 02 | Four 8-bit sample offsets, slot 0 in low bits |
| 03 | Expected byte [7:0], mask [15:8]. Default FF00 |
| 04 | Eight 4-bit trace pin IDs, low nibble first. Default 76543210. Use F for padding |
| 05 | Post-trigger words, 0–256. Default 0 |
| 06 | Post-trigger timeout cycles, 1–16777215. Default 1 |
| 07 | Replay initial value [7:0], output enables [15:8] |
| 08–17 | Four assertion slots, four words each |
| FF | Write-only control |

Unspecified fields should be zero. Pins 0–7 are bidirectional, 8–12 are
dedicated monitor inputs. Store assertion slot i at 8 + 4i (decimal).
The first word contains a 24-bit deadline or event threshold, mode [25:24]
(0 disabled, 1 deadline, 2 count, 3 balance), halt [26] and ignore overlap
[27]. Next come request/event, response and boundary sources. Each source
uses kind [28:26] (0 disabled, 1 enter pattern, 2 marker, 3 byte, 4 mismatch),
pin mask [25:13] and pattern [12:0] or marker ID [7:0].
Use the Python descriptor helper in verification/model/host.py.

Control values in bits 2:0 are 1 START with expected word count in [16:8],
2 RESTART of a validated program, 3 STOP and 4 FREEZE. START and RESTART
require busy low. STOP halts execution. FREEZE leaves execution running.
Neither shortens active post-trigger recording. Normal completion freezes
history. Read evidence before launching another run.

## Read-only status

| Address | Contents |
| --- | --- |
| 80 | Length [31:23], overflow locks [16:13], first slot mask [12:9], rollover [8], rejected write/start [7], replay [6], triggered trace [5], frozen [4], halted [3], busy [2], validated [1], trigger pulse [0] |
| 81 | Executing PC [11:3], fault [2:0] per execution-engine.md. Replay reports PC 0 and fault 1 for zero delta |
| 82 | Compared [10], saved mismatch [9], byte received [8], last byte [7:0] |
| 83 | Freeze reason [26:25] (0 running, 1 manual or normal, 2 word quota, 3 timeout), initial sample [24:17], oldest address [16:9], valid words [8:0] |
| 84 | Newest trace timestamp low 32 bits |
| 85 | First assertion failure timestamp low 32 bits |
| 86 | Primary reason [20:18], primary slot [17:16], failure time high byte [15:8], newest time high byte [7:0] |

Reasons 1–7 are timeout, overlap, extra event, missing event, extra response,
missing response and overflow. Use the first slot mask to check validity.
Each fresh run clears diagnostics. The first failure pulses UO7 for one
core cycle. Read timestamps after freeze for consistency. Times count
core cycles modulo 2^40. Capture uses synchronized levels, so observing a
driven output through its input path includes synchronization delay.

## Capture, edit and replay

Read frozen words with 82. Reorder using the oldest address and count.
The readback helper in verification/model/host.py also reconstructs timing.
Each word contains a nonzero delta [31:16], XOR mask [15:8] and full value
[7:0]. For a wrapped ring derive the baseline by XORing the oldest value
with its mask. A zero mask represents a timing extension.

Edit words on the host, set register 07 and select replay in register 00.
Load the edited words with 02 and START with their count. Channel bit i
drives UIO i if enabled. Remap channels on the host if needed. The first
enabled edge presents the baseline. Each delta counts edges from that
baseline or the prior update. The final value lasts one cycle before
release unless hold-last is selected. A zero delta stops replay with a
fault. The program bank is reused, so reload instructions to resume FSM
operation. A new run overwrites old trace metadata.
