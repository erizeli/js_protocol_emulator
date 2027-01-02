`default_nettype none
// Single-port 256 x 32 bank backed by the IHP SG13CMOS5L SRAM macro.
// A_DOUT holds its previous value when A_MEN=0 or during writes (A_REN=0).
// Contents are invalid until written and are not cleared by reset.
module event_buffer (
    input  wire        clk,
    input  wire        en,
    input  wire        write_en,
    input  wire [7:0]  addr,
    input  wire [31:0] write_data,
    output wire [31:0] read_data
);
  RM_IHPSG13_1P_256x32_c2_bm_bist sram (
      .A_CLK      (clk),
      .A_MEN      (en),
      .A_WEN      (write_en),
      .A_REN      (en && !write_en),
      .A_ADDR     (addr),
      .A_DIN      (write_data),
      .A_DLY      (1'b1),
      .A_DOUT     (read_data),
      .A_BM       (32'hffff_ffff),
      .A_BIST_CLK (1'b0),
      .A_BIST_EN  (1'b0),
      .A_BIST_MEN (1'b0),
      .A_BIST_WEN (1'b0),
      .A_BIST_REN (1'b0),
      .A_BIST_ADDR(8'b0),
      .A_BIST_DIN (32'b0),
      .A_BIST_BM  (32'b0)
  );
endmodule
`default_nettype wire
