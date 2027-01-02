`default_nettype none
// Each bit is synchronized independently. Multi-bit changes may span edges.
module pin_frontend (
    input wire clk, rst_n,
    input wire [15:0] async_pins,
    output logic [15:0] pins
);
  (* async_reg = "true" *) logic [15:0] meta;
  always_ff @(posedge clk) begin
    if (!rst_n) begin
      // Host CS_n (bit 15) idles high.
      meta <= 16'h8000;
      pins <= 16'h8000;
    end else begin
      meta <= async_pins;
      pins <= meta;
    end
  end
endmodule
`default_nettype wire
