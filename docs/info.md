## How it works

A 50 MHz programmable sequencer drives and samples digital pins. Four
independent rules monitor deadlines, event counts and outstanding requests.
The first failure pulses UO7 and triggers a configurable recording window.
An SPI host can retrieve, edit and replay timestamped transitions.

UI0, UI1 and UI2 are MOSI, SCLK and active-low CS. UO0 is MISO.
UI3–7 are additional monitor inputs. UO1–6 provide dedicated stimulus.
UIO0–7 are bidirectional protocol pins. Inputs use two sampling stages.

## How to test

Select the design, drive CS high and SCLK low, and hold reset low for
at least two core clocks. Use Mode 0, MSB first. Allow at least six core
clocks per half-period for the simulated example. Send each row under
one CS assertion. Bytes below are hexadecimal.

    01 00 00 00 00 40
    02 00 20 10 10 00 40 10 10 00 00 00 00 00
    01 FF 00 00 03 01
    81 80 00 00 00 00

This sets hold-last, loads DRIVE, OE and HALT, starts three words and
reads status. Expect UIO0 driven high and status bits 4 and 3 set.
See docs/host.md in the repository for all commands and registers.

## External hardware

Use a dedicated SPI controller and compatible digital signal levels.
MISO drives low when inactive. Use pull-ups for open-drain buses and
external transceivers or level shifters where required. Avoid driving a
line against another active output. Physical timing remains unverified.
