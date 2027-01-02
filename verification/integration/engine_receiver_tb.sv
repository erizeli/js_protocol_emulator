`default_nettype none

// Simulation only. The test drives the synchronous SRAM response.
module engine_receiver_tb (
    input wire clk, rst_n, start,
    input wire [8:0] length,
    input wire [12:0] pins,
    input wire [31:0] read_data,
    input wire [7:0] expected, compare_mask, offset,
    input wire lsb_first, auto_compare,
    output wire read_en, halted, executing,
    output wire [7:0] read_addr,
    output wire [8:0] pc,
    output wire [2:0] fault,
    output wire sample_valid, marker_valid,
    output wire [7:0] marker_id,
    output wire byte_valid, mismatch_event, result_valid, mismatch,
    output wire [7:0] byte_value
);
  wire sample_bit, sample_compare, sample_clear;
  execution_engine engine (
      .clk(clk), .rst_n(rst_n), .start(start), .stop(1'b0), .assertion_halt(1'b0),
      .program_length(length), .expected_length(length), .hold_last(1'b0),
      .idle_value(6'b0), .pins(pins), .slot_pins(16'hfff0), .slot_offsets({24'b0, offset}),
      .result_valid(result_valid), .mismatch(mismatch),
      .read_en(read_en), .read_addr(read_addr), .read_data(read_data),
      .executing(executing), .pc(pc), .halted(halted), .finishing(), .fault(fault),
      .outputs(), .enables(), .stimulus(),
      .sample_valid(sample_valid), .sample_bit(sample_bit),
      .sample_compare(sample_compare), .sample_clear(sample_clear),
      .marker_valid(marker_valid), .marker_id(marker_id)
  );

  receiver rx (
      .clk(clk), .rst_n(rst_n), .start(start),
      .sample_valid(sample_valid), .sample_bit(sample_bit),
      .sample_compare(sample_compare), .sample_clear(sample_clear),
      .lsb_first(lsb_first), .auto_compare(auto_compare),
      .expected(expected), .compare_mask(compare_mask),
      .byte_valid(byte_valid), .byte_value(byte_value), .mismatch_event(mismatch_event),
      .result_valid(result_valid), .mismatch(mismatch)
  );
endmodule

`default_nettype wire
