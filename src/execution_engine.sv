`default_nettype none

// One-cycle synchronous program read port. Configuration is stable during a run.
// Sample and marker strobes are consumed ON the executing edge, like pin inputs.
module execution_engine (
    input  wire clk, rst_n, start, stop, assertion_halt,
    input  wire [8:0] program_length, expected_length,
    input  wire hold_last,
    input  wire [5:0] idle_value,
    input  wire [12:0] pins,
    input  wire [15:0] slot_pins,
    input  wire [31:0] slot_offsets,
    input  wire result_valid, mismatch,

    output wire read_en,
    output wire [7:0] read_addr,
    input  wire [31:0] read_data,

    output wire executing,
    output logic [8:0] pc,
    output wire halted, finishing,
    output logic [2:0] fault,
    output logic [7:0] outputs, enables,
    output logic [5:0] stimulus,
    output wire sample_valid, sample_bit, sample_compare, sample_clear,
    output wire marker_valid,
    output wire [7:0] marker_id
);
  localparam logic [2:0] HALT = 0, DRIVE = 1, OE = 2, WAIT_PIN = 3,
                         BRANCH = 4, JUMP = 5, MARK = 6, DRIVE_SAMPLE = 7;
  localparam logic [2:0] OK = 0, LENGTH = 1, ILLEGAL = 2, BOUNDS = 3,
                         NO_RESULT = 4, BAD_SLOT = 5;
  typedef enum logic [1:0] {IDLE, PRIME, RUN, HALTED} state_t;
  state_t state;

  logic [31:0] current, prefetched;
  logic buffered, redirect, have_result, saved_mismatch;
  logic [8:0] destination;
  logic [11:0] elapsed;
  wire [2:0] opcode;
  wire illegal, bank, clear_rx, compare, level;
  wire [7:0] pin_mask, pin_value, target;
  wire [11:0] hold_minus_one;
  wire [1:0] slot;
  wire [3:0] source;

  instruction_decoder decoder (
      .word(current), .opcode(opcode), .illegal(illegal), .bank(bank),
      .pin_mask(pin_mask), .pin_value(pin_value), .hold_minus_one(hold_minus_one),
      .slot(slot), .clear_rx(clear_rx), .compare(compare), .source(source),
      .level(level), .target(target), .marker(marker_id)
  );

  wire [3:0] sample_pin = slot_pins[slot*4 +: 4];
  wire [7:0] offset = slot_offsets[slot*8 +: 8];
  wire [15:0] inputs_ext = {3'b0, pins};
  wire condition_bit = (source == 13) ?
      (result_valid ? mismatch : saved_mismatch) : inputs_ext[source];
  wire transfer = opcode == BRANCH || opcode == JUMP;
  wire [8:0] sequential = pc + 9'd1;
  wire [8:0] selected_pc = (opcode == JUMP || condition_bit == level) ?
                            {1'b0, target} : sequential;
  wire length_ok = program_length != 0 && program_length <= 256 &&
                   program_length == expected_length;
  wire advance = opcode == WAIT_PIN ? condition_bit == level : elapsed == hold_minus_one;

  // Validate only the current word. A speculative read can contain garbage.
  logic [2:0] error;
  always @* begin
    error = OK;
    if (pc >= program_length)
      error = BOUNDS;
    else if (illegal)
      error = ILLEGAL;
    else if (transfer && {1'b0, target} >= program_length)
      error = BOUNDS;
    else if (opcode == BRANCH && source == 13 && !have_result && !result_valid)
      error = NO_RESULT;
    else if (opcode == DRIVE_SAMPLE &&
             (sample_pin > 12 || offset > hold_minus_one[7:0]))
      error = BAD_SLOT;
  end

  assign finishing = state == RUN && (stop || error != OK || opcode == HALT || assertion_halt);
  assign halted = state == HALTED;
  assign executing = state == RUN && rst_n && !start && !stop;
  wire issue = executing && !redirect && error == OK;
  assign marker_valid = issue && opcode == MARK;
  assign sample_valid = issue && opcode == DRIVE_SAMPLE && elapsed == {4'b0, offset};
  assign sample_bit = inputs_ext[sample_pin];
  assign sample_clear = sample_valid && clear_rx;
  assign sample_compare = sample_valid && compare;

  // At entry to RUN, read_data already contains PC+1. Bypass the buffer
  // on immediate advances. On a stall, save this response exactly once.
  logic [8:0] request;
  logic fetch;
  always @* begin
    request = 0;
    fetch = 1'b0;
    if (start) begin
      fetch = length_ok;
    end else if (state == PRIME) begin
      request = 1;
      fetch = 1'b1;
    end else if (state == RUN && !assertion_halt && error == OK) begin
      if (redirect) begin
        request = destination + 9'd1;
        fetch = destination < program_length;
      end else if (transfer) begin
        request = selected_pc;
        fetch = 1'b1;
      end else if (opcode != HALT && advance) begin
        request = sequential + 9'd1;
        fetch = 1'b1;
      end
    end
  end
  assign read_en = rst_n && !stop && fetch && request < program_length;
  assign read_addr = request[7:0];

  wire [7:0] bits_to_set = pin_value & pin_mask;
  always_ff @(posedge clk) begin
    if (!rst_n) begin
      state <= IDLE;
      pc <= 0;
      fault <= OK;
      outputs <= 0;
      enables <= 0;
      stimulus <= 0;
      elapsed <= 0;
      buffered <= 0;
      redirect <= 0;
      have_result <= 0;
      saved_mismatch <= 0;
      current <= 0;
      prefetched <= 0;
      destination <= 0;
    end else if (stop && (state == RUN || state == PRIME)) begin
      state <= HALTED;
      if (!hold_last) begin
        enables <= 0;
        stimulus <= idle_value;
      end
    end else if (start && !stop) begin
      state <= length_ok ? PRIME : HALTED;
      fault <= length_ok ? OK : LENGTH;
      pc <= 0;
      outputs <= 0;
      enables <= 0;
      stimulus <= idle_value;
      elapsed <= 0;
      buffered <= 0;
      redirect <= 0;
      have_result <= 0;
    end else if (state == PRIME) begin
      current <= read_data;
      state <= RUN;
    end else if (state == RUN) begin
      if (result_valid) begin
        have_result <= 1;
        saved_mismatch <= mismatch;
      end
      if (issue && elapsed == 0) begin
        if (opcode == OE)
          enables <= (enables & ~pin_mask) | bits_to_set;
        else if (opcode == DRIVE || opcode == DRIVE_SAMPLE) begin
          if (bank)
            stimulus <= (stimulus & ~pin_mask[5:0]) | bits_to_set[5:0];
          else
            outputs <= (outputs & ~pin_mask) | bits_to_set;
        end
      end

      if (error != OK || opcode == HALT || assertion_halt) begin
        // Assertion halt commits this edge. STOP above suppresses it.
        state <= HALTED;
        fault <= error;
        if (!hold_last) begin
          enables <= 0;
          stimulus <= idle_value;
        end
      end else if (redirect) begin
        // Second transfer cycle consumes only the chosen path.
        pc <= destination;
        current <= read_data;
        redirect <= 0;
      end else if (transfer) begin
        destination <= selected_pc;
        redirect <= 1;
        buffered <= 0;
      end else if (advance) begin
        pc <= sequential;
        current <= buffered ? prefetched : read_data;
        buffered <= 0;
        elapsed <= 0;
      end else begin
        if (!buffered) begin
          prefetched <= read_data;
          buffered <= 1;
        end
        if (opcode != WAIT_PIN)
          elapsed <= elapsed + 12'd1;
      end
    end
  end
endmodule

`default_nettype wire
