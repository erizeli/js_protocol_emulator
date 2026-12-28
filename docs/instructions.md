# Protocol instructions — v0

Each program address (0–255) holds one 32-bit word. Bits 31–29 select
the operation. Unused bits must be zero. The host loads the program
before starting at address 0. The standalone
[RTL decoder](../src/instruction_decoder.sv) maps a 32-bit word to its
opcode and operands combinationally. It outputs the encoded hold minus
one and zeroes unused operands on legal instructions. When illegal is
high, ignore all operands. Program bounds, configured sample offsets
and comparison validity require execution context.

## Output instructions

| Bits | Field | Meaning |
| --- | --- | --- |
| 31–29 | Opcode | 001 DRIVE, 010 OE |
| 28 | Bank | 0 for eight bidirectional pins, 1 for six stimulus outputs |
| 27–20 | Mask | A 1 selects a pin to update |
| 19–12 | Value | New levels for DRIVE or output enables for OE |
| 11–0 | Hold minus one | 0–4095 encodes 1–4096 core cycles |

Unselected bits retain their values. DRIVE updates the output latch
even when a pin is released. OE enables driving with 1 and releases
with 0. OE only applies to bank 0. Bank 1 uses bits 0–5 of mask and
value. Use a zero-mask DRIVE for a delay or to extend a long hold.

If an instruction starts at edge t and holds for N cycles, its update
takes effect at t and the next sequential instruction starts at t + N.
No fetch cycle is added. Verify that prefetch can sustain this with the
selected SRAM, especially for consecutive one-cycle instructions.

## Control instructions

| Opcode | Operation | Fields and behavior |
| --- | --- | --- |
| 000 | HALT | Stop and apply the configured D24 output policy. |
| 011 | WAIT | Pin [28:25], level [24]. Advance one cycle after the first matching sample, including the entry sample. |
| 100 | BRANCH | Source [28:25], level [24], target [7:0]. Sample once and jump on match, else advance. |
| 101 | JUMP | Always go to target [7:0]. |
| 110 | MARK | Pulse marker ID [7:0] for one cycle, then advance. |
| 111 | DRIVE_SAMPLE | Drive and sample once using a configured pin and offset. |

Pin IDs 0–7 select bidirectional inputs and 8–12 select monitor inputs.
WAIT checks a level, so wait for high then low to detect a falling
transition. Configure an independent deadline rule to halt a stuck wait.
Budget two cycles for JUMP and either BRANCH outcome, holding outputs
unchanged. Validate that budget against SRAM latency. End programs with
HALT or an explicit jump. Assertion rules and trace entries are separate
from these instructions.

## UART transmit example

Send 0x53 at 115,200 baud, 8 data bits, no parity, one stop bit (8N1).
At 50 MHz, round 50,000,000 / 115,200 to 434 clocks per bit.
Encode 433 (0x1B1) in the hold field. Each bit lasts 8.68 µs.

Use bank 0, mask 0x01 for TX. Start with outputs released. Preload
high before enabling TX to avoid a spurious low pulse. Configure
hold-last on halt so TX stays high. Cycle 0 below is the start bit.

| Address | First cycle | Word | TX action |
| --- | ---: | --- | --- |
| 0 | -435 | 0x20101000 | Preload high while released |
| 1 | -434 | 0x401011B1 | Enable output and idle high |
| 2 | 0 | 0x201001B1 | Start low |
| 3 | 434 | 0x201011B1 | Data bit 0 = 1 |
| 4 | 868 | 0x201011B1 | Data bit 1 = 1 |
| 5 | 1302 | 0x201001B1 | Data bit 2 = 0 |
| 6 | 1736 | 0x201001B1 | Data bit 3 = 0 |
| 7 | 2170 | 0x201011B1 | Data bit 4 = 1 |
| 8 | 2604 | 0x201001B1 | Data bit 5 = 0 |
| 9 | 3038 | 0x201011B1 | Data bit 6 = 1 |
| 10 | 3472 | 0x201001B1 | Data bit 7 = 0 |
| 11 | 3906 | 0x201011B1 | Stop high |
| 12 | 4340 | 0x00000000 | Halt, retaining idle high |

The frame takes 4,340 cycles (86.8 µs). Bits 0 and 1 keep TX high for
868 cycles. A transition trace sees no edge at cycle 868. A compiler
could combine those two instructions into one DRIVE with hold field 867.

## SPI mode 0 example

Act as controller and send 0x53, MSB first (01010011), at 1 MHz.
Use bank 0 bits 2, 1 and 0 for CS_n, SCLK and MOSI. Leave MISO on
bit 3 as an input. Use hold-last on halt. This bus is independent
of the SPI port used to load the program.

The pseudocode below uses mask, value and actual cycles. Expand the
loop in Python. Each half-period is 25 core cycles at 50 MHz.

```text
DRIVE 111, 100, 1         # Preload inactive CS and low clock
OE    111, 111, 25        # Enable three outputs
for b in 01010011:
    DRIVE 111, 00b, 25    # Select device, clock low, set data
    DRIVE 010, 010, 25    # Rising edge, device samples data
DRIVE 010, 000, 25        # Last falling edge, retain MOSI
DRIVE 100, 100, 25        # Deselect
HALT
```

The eight rising edges occur at cycles 25, 75, …, 375 relative to
selection. This uses 21 words. With five fixed words, 15 arbitrary
bytes fit in one unrolled transfer. Check the target's setup and hold
requirements. Trace SCLK and MISO for offline decoding. A BRANCH
can test one input but cannot assemble a received byte.

## I²C single-controller write example

Assume an idle bus with external pull-ups. Write 0x53 to 7-bit address
0x50. Send 0xA0 (address shifted left plus write bit), then 0x53,
both MSB first. Use bank 0 bits 1 and 0 for SCL and SDA. Preload both
output latches low while released. Only change OE afterward. Enabling
pulls low and disabling releases the line. Never actively drive high.

Use a nominal 100 kHz clock with 250 cycles per half-period, allowing
extra time for waits. DELAY N means a zero-mask DRIVE for N cycles.

```text
OE 11, 01, 250            # START, pull SDA low while SCL is high
for each byte in [0xA0, 0x53]:
    for each bit b, MSB first:
        OE 10, 10, 5      # Pull SCL low before changing SDA
        OE 01, !b, 245    # Pull SDA low for 0, release for 1
        OE 10, 00, 1      # Release SCL
        WAIT SCL, 1       # Allow the target to stretch the clock
        DELAY 250         # Hold high after observing SCL high
    OE 10, 10, 5          # Begin ninth clock
    OE 01, 00, 245        # Release SDA for the target
    OE 10, 00, 1
    WAIT SCL, 1
    DELAY 125
    BRANCH SDA, 1, nack   # High means NACK
    DELAY 123             # Includes two branch cycles in high budget
stop:
OE 10, 10, 5
OE 01, 01, 245            # Ensure SDA low before raising SCL
OE 10, 00, 1
WAIT SCL, 1
DELAY 250
OE 01, 00, 250            # STOP, release SDA while SCL is high
HALT
nack:
MARK NACK
DELAY 120                 # Balance MARK and JUMP overhead
JUMP stop
```

With a one-word preload this uses 106 words. Configure an independent
deadline to halt and release the bus if SCL stays low. Check actual pin
rise times and input sampling latency before claiming bus timing.
This example assumes no competing controller or arbitration.

## Combined sampling (D29–D32)

DRIVE_SAMPLE uses opcode 111 and the same bank, mask and value as
DRIVE. Bits 11–10 select one of four preconfigured (input pin, offset)
pairs. Bit 9 is CLEAR_RX and bit 8 is COMPARE. Bits 7–0 encode hold
minus one (1–256 cycles). Ordinary DRIVE and OE still support 1–4096 cycles.

Each pair specifies an input ID (0–12) and a cycle offset (0–255).
For a hold of N cycles starting at t, sample once at t + offset.
Require offset < N. A zero mask leaves outputs unchanged.

CLEAR_RX discards any partial byte immediately before this sample,
which becomes the first bit of a new byte. The last comparison result
is retained.

- SPI mode 0: configure slot 0 for MISO (pin 3), offset 12. Replace
  the clock-high DRIVE with 0xE0202018 to sample 12 cycles into the
  25-cycle high phase without extending it.
- I²C read: after releasing SDA and observing SCL high, use slot 1
  for SDA (pin 0), offset 125. Word 0xE00004F9 samples during a
  250-cycle hold without driving either line.

## Received byte comparison (D33)

For an assembled byte, a mismatch occurs when
`((received ^ expected) & mask) != 0`. Mask 0xFF checks every bit.
Mask 0x00 ignores all bits.

With expected 0x50 and mask 0xF0, only the upper four bits matter.
Both 0x53 and 0x5F match. A received 0x43 fails because bit 4 differs.

## Comparison timing (D34, D36)

Automatic mode checks every completed byte regardless of COMPARE.
In explicit mode, set bit 8 on the eighth sample to compare the byte
including that sample. Leave it clear to skip the check. No extra
instruction or hold cycles are needed.

For the SPI example, use `0xE0202118` instead of `0xE0202018` on the
eighth clock-high phase to request comparison. Both hold for 25 cycles.

## Receive bit order (D35)

Choose the order once before starting the program. In LSB-first mode,
the first sample becomes bit 0. In MSB-first mode, it becomes bit 7.
UART data samples `11001010` (LSB first) and SPI samples `01010011`
(MSB first) both produce 0x53. Use the same expected value and mask
for both. Exclude framing bits from the eight data samples.

## Branching on comparison results (D37)

A failed comparison sends a mismatch event to the assertion engine.
The FSM may also branch on the result. A retry requires a non-halting
assertion action and must account for the two-cycle branch budget.

Use BRANCH source 13 for the comparison result,
with bit 24 set for mismatch or clear for match. Physical inputs use
sources 0–12. WAIT remains pin-only.

Under D38, the result persists until the next comparison. To verify
explicit mode, expect 0x53 with mask 0xFF and allow execution to continue.
Compare 0x43, skip comparison on 0x53, then branch on mismatch. The
branch must be taken without another mismatch event. Now compare 0x53
and repeat the branch. It must fall through.
