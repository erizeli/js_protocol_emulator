`default_nettype none

// Decode one program word. The executor must suppress all effects when illegal.
module instruction_decoder (
    input  wire [31:0] word,
    output wire [2:0]  opcode,
    output logic       illegal,
    output logic       bank,
    output logic [7:0] pin_mask,
    output logic [7:0] pin_value,
    output logic [11:0] hold_minus_one,
    output logic [1:0] slot,
    output logic       clear_rx,
    output logic       compare,
    output logic [3:0] source,
    output logic       level,
    output logic [7:0] target,
    output logic [7:0] marker
);
  localparam logic [2:0] HALT = 3'd0, DRIVE = 3'd1, OE = 3'd2, WAIT_PIN = 3'd3,
                         BRANCH = 3'd4, JUMP = 3'd5, MARK = 3'd6, DRIVE_SAMPLE = 3'd7;

  assign opcode = word[31:29];

  always @* begin
    illegal = 1'b0;
    bank = 1'b0;
    pin_mask = 8'd0;
    pin_value = 8'd0;
    hold_minus_one = 12'd0;
    slot = 2'd0;
    clear_rx = 1'b0;
    compare = 1'b0;
    source = 4'd0;
    level = 1'b0;
    target = 8'd0;
    marker = 8'd0;

    case (opcode)
      HALT: illegal = |word[28:0];

      DRIVE, OE, DRIVE_SAMPLE: begin
        bank = word[28];
        pin_mask = word[27:20];
        pin_value = word[19:12];
        // Bank 1 has six dedicated outputs and no output enables.
        illegal = word[28] && ((opcode == OE) || |word[27:26] || |word[19:18]);
        if (opcode == DRIVE_SAMPLE) begin
          slot = word[11:10];
          clear_rx = word[9];
          compare = word[8];
          hold_minus_one = {4'b0, word[7:0]};
        end else begin
          hold_minus_one = word[11:0];
        end
      end

      WAIT_PIN, BRANCH: begin
        source = word[28:25];
        level = word[24];
        if (opcode == BRANCH) begin
          // Source 13 tests the saved result (0 match, 1 mismatch).
          target = word[7:0];
          illegal = (word[28:25] > 4'd13) || |word[23:8];
        end else begin
          illegal = (word[28:25] > 4'd12) || |word[23:0];
        end
      end

      JUMP: begin
        target = word[7:0];
        illegal = |word[28:8];
      end

      MARK: begin
        marker = word[7:0];
        illegal = |word[28:8];
      end

      default: illegal = 1'b1;
    endcase
  end
endmodule

`default_nettype wire
