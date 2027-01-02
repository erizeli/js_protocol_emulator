`default_nettype none
// Each slot has a control word followed by request, response and end sources.
// A source is {kind[2:0], mask[12:0], value[12:0]}.
module assertion_engine #(
    parameter integer WIDTH = 24
) (
    input wire clk, rst_n, start, tick,
    input wire [12:0] pins,
    input wire marker_valid, byte_valid, mismatch_event,
    input wire [7:0] marker_id,
    input wire [39:0] timestamp,
    input wire [511:0] rules,
    output wire [3:0] failures,
    output wire halt, trigger,
    output logic [3:0] first_mask,
    output logic [39:0] first_time,
    output logic [2:0] first_reason,
    output wire [1:0] first_slot,
    output wire [3:0] overflow
);
  wire _unused = &{1'b0, rules}; // Reserved register fields.
  logic [12:0] previous;
  logic history;
  wire [3:0] stops;
  wire [2:0] reason [0:3];

  function automatic hit(input [28:0] src, input [12:0] now_pins, old_pins,
                         input history_valid, mark, received, bad, input [7:0] id);
    case (src[28:26])
      1: hit = history_valid && ((now_pins & src[25:13]) == src[12:0]) &&
                              ((old_pins & src[25:13]) != src[12:0]);
      2: hit = mark && id == src[7:0];
      3: hit = received;
      4: hit = bad;
      default: hit = 0;
    endcase
  endfunction

  for (genvar i = 0; i < 4; i = i+1) begin : slot
    wire [1:0] mode = rules[128*i+24 +: 2];
    wire [WIDTH-1:0] limit = rules[128*i +: WIDTH];
    wire [2:0] events;
    for (genvar j = 0; j < 3; j = j+1) begin : sources
      assign events[j] = hit(rules[128*i+32*(j+1) +: 29], pins, previous,
                             history, marker_valid, byte_valid, mismatch_event, marker_id);
    end
    wire req = events[0], resp = events[1], boundary = events[2];
    logic [WIDTH-1:0] count, next_count;
    logic locked, next_locked;
    logic [2:0] why;
    assign overflow[i] = locked;
    assign failures[i] = tick && !start && rst_n && why != 0;
    assign stops[i] = failures[i] && rules[128*i+26];
    assign reason[i] = why;

    always @* begin
      next_count = count;
      next_locked = locked;
      why = 0;
      if (mode == 1) begin
        // A response at the deadline wins. Overlap never restarts the timer.
        if (count == 0) begin
          if (req && !resp) next_count = limit;
        end else if (resp) begin
          next_count = req ? limit : 0;
        end else begin
          next_count = count - 1'b1;
          if (count == 1) why = 1;
          else if (req && !rules[128*i+27]) why = 2;
        end
      end else if (mode[1]) begin
        if (!locked) begin
          // A simultaneous request and response leave the balance intact.
          if (req && (mode == 2 || !resp)) begin
            if (&count) begin
              next_locked = 1;
              why = 7;
            end else begin
              next_count = count + 1'b1;
              if (mode == 2 && count >= limit) why = 3;
            end
          end else if (mode == 3 && resp && !req) begin
            if (count == 0) why = 5;
            else next_count = count - 1'b1;
          end
          if (boundary && why == 0) begin
            if (mode == 2 && next_count < limit) why = 4;
            if (mode == 3 && next_count != 0) why = 6;
          end
        end
        if (boundary) begin
          next_count = 0;
          next_locked = 0;
        end
      end
    end
    always_ff @(posedge clk) begin
      if (!rst_n || start) begin
        count <= 0;
        locked <= 0;
      end else if (tick) begin
        count <= next_count;
        locked <= next_locked;
      end
    end
  end

  function automatic [1:0] priority_slot(input [3:0] mask);
    priority_slot = mask[0] ? 0 : mask[1] ? 1 : mask[2] ? 2 : mask[3] ? 3 : 0;
  endfunction
  assign first_slot = priority_slot(first_mask);
  assign halt = |stops;
  assign trigger = (|failures) && first_mask == 0;
  always_ff @(posedge clk) begin
    if (!rst_n || start) begin
      history <= 0;
      previous <= 0;
      first_mask <= 0;
      first_time <= 0;
      first_reason <= 0;
    end else if (tick) begin
      history <= 1;
      previous <= pins;
      if (trigger) begin
        first_mask <= failures;
        first_time <= timestamp;
        first_reason <= reason[priority_slot(failures)];
      end
    end
  end
endmodule
`default_nettype wire
