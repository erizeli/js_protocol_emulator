`default_nettype none
module trace_capture (
    input wire clk, rst_n, start, tick, trigger, freeze,
    input wire [12:0] pins,
    input wire [31:0] channels,
    input wire [8:0] post_limit,
    input wire [23:0] timeout_cycles,
    input wire [39:0] timestamp,
    output wire write_en,
    output logic [7:0] write_addr,
    output wire [31:0] write_data,
    output logic [8:0] valid_count,
    output logic [7:0] initial_value,
    output logic [39:0] newest_time,
    output logic frozen, triggered,
    output logic [1:0] freeze_reason
);
  wire [15:0] extended = {3'b0, pins};
  wire [7:0] selected;
  for (genvar i=0; i<8; i=i+1) begin : mux
    assign selected[i] = extended[channels[i*4 +: 4]];
  end
  logic history;
  logic [7:0] previous;
  logic [15:0] delta;
  logic [8:0] remaining;
  logic [23:0] timer;
  wire [7:0] changed = previous ^ selected;
  assign write_en = rst_n && !start && tick && !frozen && history &&
                    ((|changed) || (&delta));
  assign write_data = {delta, changed, selected};

  always_ff @(posedge clk) begin
    if (!rst_n || start) begin
      history <= 0;
      previous <= 0;
      initial_value <= 0;
      write_addr <= 0;
      valid_count <= 0;
      newest_time <= 0;
      delta <= 1;
      frozen <= 0;
      triggered <= 0;
      remaining <= 0;
      timer <= 0;
      freeze_reason <= 0;
    end else if (!frozen && tick) begin
      if (!history) begin
        initial_value <= selected;
        history <= 1;
      end else if (write_en) begin
        delta <= 1;
        newest_time <= timestamp;
        write_addr <= write_addr + 1'b1;
        if (!valid_count[8]) valid_count <= valid_count + 1'b1;
      end else begin
        delta <= delta + 1'b1;
      end
      previous <= selected;

      // Include a trigger-edge change in history. Count subsequent writes only.
      if (triggered) begin
        timer <= timer - 1'b1;
        if (write_en) remaining <= remaining - 1'b1;
        if (write_en && remaining == 1) begin
          frozen <= 1;
          freeze_reason <= 2;
        end else if (timer <= 1) begin
          frozen <= 1;
          freeze_reason <= 3;
        end
      end else if (trigger) begin
        triggered <= 1;
        remaining <= post_limit;
        timer <= timeout_cycles;
        if (post_limit == 0) begin
          frozen <= 1;
          freeze_reason <= 2;
        end
      end else if (freeze) begin
        frozen <= 1;
        freeze_reason <= 1;
      end
    end
  end
endmodule
`default_nettype wire
