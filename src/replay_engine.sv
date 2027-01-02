`default_nettype none
// Replay host-edited trace words from the program bank. The SRAM holds
// read_data when idle. Advance its address on the exact transition edge.
module replay_engine (
    input wire clk, rst_n, start, stop, assertion_halt, hold_last,
    input wire [8:0] length,
    input wire [7:0] baseline, drive_mask,
    input wire [31:0] read_data,
    output wire read_en,
    output wire [7:0] read_addr,
    output logic [7:0] outputs, enables,
    output wire executing, halted, finishing,
    output logic invalid
);
  typedef enum logic [1:0] {IDLE, PRIME, RUN, DONE} state_t;
  state_t state;
  logic [8:0] remaining;
  logic [15:0] elapsed;
  logic [7:0] next_addr;
  wire [15:0] delta = read_data[31:16];
  wire [7:0] mask = read_data[15:8];
  wire valid_length = length != 0 && length <= 256;
  wire apply_word = state == RUN && remaining != 0 && elapsed == delta;
  assign executing = state == RUN && rst_n && !start && !stop;
  assign finishing = state == RUN && (stop || remaining == 0 || delta == 0 || assertion_halt);
  assign halted = state == DONE;
  assign read_en = rst_n && !stop && (start ? valid_length :
                   (apply_word && remaining > 1 && !assertion_halt));
  assign read_addr = start ? 0 : next_addr;
  always_ff @(posedge clk) begin
    if (!rst_n) begin
      state <= IDLE;
      remaining <= 0;
      elapsed <= 0;
      outputs <= 0;
      enables <= 0;
      next_addr <= 0;
      invalid <= 0;
    end else if (start) begin
      state <= valid_length ? PRIME : DONE;
      invalid <= !valid_length;
      remaining <= length;
      next_addr <= 1;
      elapsed <= 1;
      outputs <= baseline;
      enables <= 0;
    end else if (stop && (state == RUN || state == PRIME)) begin
      state <= DONE;
      if (!hold_last) enables <= 0;
    end else if (state == PRIME) begin
      enables <= drive_mask;
      state <= RUN;
    end else if (state == RUN) begin
      if (remaining == 0 || delta == 0 || assertion_halt) begin
        state <= DONE;
        invalid <= remaining != 0 && delta == 0;
        if (!hold_last) enables <= 0;
      end
      if (apply_word) begin
        outputs <= (outputs & ~mask) | (read_data[7:0] & mask);
        next_addr <= next_addr + 1'b1;
        remaining <= remaining - 1'b1;
        elapsed <= 1;
      end else elapsed <= elapsed + 1'b1;
    end
  end
endmodule
`default_nettype wire
