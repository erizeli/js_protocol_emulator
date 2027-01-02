# Execution engine

The standalone engine instantiates the instruction decoder. It expects
synchronized inputs and a fixed-latency program read port. SRAM, input
synchronizers, SPI, receiver, assertion and trace RTL are outside this block.

## Clock and instruction timing

- Reset is synchronous active-low. Reset releases bidirectional pins and
  clears output latches, dedicated stimulus, saved result validity and faults.
- Pulse start for one edge with stable configuration. For restart, repeat
  start with the loaded length. Stop has priority over start. Use lengths
  of 1–256 words and keep configuration stable through execution.
- A valid start at edge T requests address 0. At T+1 the engine captures
  word 0 and requests word 1 if present. Python cycle zero is T+2.
  Sample read_addr on each edge with read_en high and return read_data
  for the next edge. No stalls are supported on this dedicated port.
- Each execution edge uses the pre-edge PC and synchronized pin levels.
  Observe outputs, enables, stimulus, halted and fault after the edge.
  The ninth PC bit distinguishes falling past word 255 from address zero.
- Holds and WAIT save the next word in a single register. Sequential
  one-cycle actions bypass that register. BRANCH and JUMP take two cycles
  even on fall-through. Only the first edge chooses the destination.

## Peripheral connections

Slot i occupies bits 4i through 4i+3 of slot_pins and bits 8i through
8i+7 of slot_offsets. Use pin ID 15 for unused slots. On sample_valid,
consume sample_bit, sample_clear and sample_compare at the same edge.
Likewise capture marker_id on marker_valid. Strobes may be consecutive.
Supply a new comparison via result_valid and mismatch before the branch
edge. It takes priority over the stored result. A skipped comparison
leaves result_valid low and the previous result intact.

Stop suppresses the executing instruction. Assertion halt applies after
the current action. HALT, stop, assertion halt and execution faults
release enables and set stimulus to idle_value unless hold_last is set.
Start clears execution state and initializes stimulus to idle_value.

## Execution faults

| Code | Meaning |
| --- | --- |
| 0 | No fault |
| 1 | Invalid loaded length or expected length mismatch |
| 2 | Illegal instruction encoding |
| 3 | PC or encoded jump/branch target outside loaded program |
| 4 | Comparison branch before the first valid result |
| 5 | Invalid sample pin or offset outside hold |

Faults persist until reset or start. Python validates the entire program
on load. Hardware checks each instruction only when it reaches execution,
including an untaken branch's target. Discarded speculative words never
cause faults. Tests compare valid runs to Python and check fault codes
separately.

## Receiver feedback

The [receiver](../src/receiver.sv) accepts the engine's four sample
signals directly. Keep expected, compare_mask, auto_compare and lsb_first
stable during a run. Synchronous reset or start discards partial data and
pending results. CLEAR_RX discards the partial prefix and accepts the
current sample as bit one. Idle cycles leave the prefix alone.

On the eighth sample edge, byte_valid qualifies byte_value, including the
incoming bit. A monitor can consume mismatch_event on that same edge.
Both are combinational strobes for always-ready consumers. For explicit
comparison, only sample_compare on that edge matters. Automatic mode
checks every byte. Mask bits set to one participate in comparison.

The receiver registers result_valid and mismatch for the next engine
edge. A skipped comparison emits byte_valid without a result. The engine
retains the previous comparison for source 13. Both the integration harness and the
Tiny Tapeout top connect these ports.
