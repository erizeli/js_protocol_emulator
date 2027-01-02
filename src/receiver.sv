`default_nettype none

// Single serial receive stream. All sample controls refer to the same edge.
module receiver (
    input  wire clk, rst_n, start,
    input  wire sample_valid, sample_bit, sample_compare, sample_clear,
    input  wire lsb_first, auto_compare,
    input  wire [7:0] expected, compare_mask,

    // Consumed on the eighth sample edge by the monitor.
    output wire byte_valid,
    output wire [7:0] byte_value,
    output wire mismatch_event,

    // Registered for the execution engine's next edge.
    output logic result_valid, mismatch
);
  logic [2:0] count;
  logic [7:0] partial;

  // CLEAR_RX discards the old prefix but keeps the incoming first bit.
  wire [7:0] prefix = sample_clear ? 8'b0 : partial;
  assign byte_value = lsb_first ? {sample_bit, prefix[7:1]} :
                                  {prefix[6:0], sample_bit};
  assign byte_valid = rst_n && !start && sample_valid && !sample_clear && count == 7;
  wire check_byte = byte_valid && (auto_compare || sample_compare);
  assign mismatch_event = check_byte && |((byte_value ^ expected) & compare_mask);

  always_ff @(posedge clk) begin
    if (!rst_n || start) begin
      partial <= 0;
      count <= 0;
      result_valid <= 0;
      mismatch <= 0;
    end else begin
      // The executor saves the result. A skipped byte must not replace it.
      result_valid <= check_byte;
      mismatch <= mismatch_event;
      if (sample_valid) begin
        if (byte_valid) begin
          partial <= 0;
          count <= 0;
        end else begin
          partial <= byte_value;
          count <= sample_clear ? 3'd1 : count + 3'd1;
        end
      end
    end
  end
endmodule

`default_nettype wire
