`default_nettype none
// Mode 0, MSB first. CS, SCLK and MOSI have already crossed into clk.
// Read data must be ready before the falling edge following the header/word.
module spi_host (
    input wire clk, rst_n, cs_n, sclk, mosi,
    output wire miso,
    output logic [7:0] command, addr,
    output logic write_valid,
    output logic [7:0] write_addr,
    output logic [31:0] write_data,
    input wire [31:0] read_data,
    output wire reading
);
  logic prev_clk, header, exhausted;
  logic [4:0] bit_count;
  logic [30:0] rx;
  logic [31:0] tx;
  wire [31:0] received = {rx, mosi};
  wire burst = command == 8'h02 || command == 8'h82;
  assign reading = !cs_n && header && !exhausted && command[7];
  assign miso = reading && tx[31];

  always_ff @(posedge clk) begin
    write_valid <= 0;
    prev_clk <= sclk;
    if (!rst_n || cs_n) begin
      header <= 0;
      exhausted <= 0;
      bit_count <= 0;
      rx <= 0;
      tx <= 0;
      command <= 0;
      addr <= 0;
      write_addr <= 0;
      write_data <= 0;
    end else if (!prev_clk && sclk && !exhausted) begin
      rx <= received[30:0];
      bit_count <= bit_count + 1'b1;
      if (!header && bit_count == 15) begin
        header <= 1;
        command <= received[15:8];
        addr <= received[7:0];
        bit_count <= 0;
      end else if (header && bit_count == 31) begin
        write_valid <= !command[7];
        write_addr <= addr;
        write_data <= received;
        if (!burst || addr == 255) exhausted <= 1;
        else addr <= addr + 1'b1;
      end
    end else if (prev_clk && !sclk && reading) begin
      tx <= bit_count == 0 ? read_data : {tx[30:0], 1'b0};
    end
  end
endmodule
`default_nettype wire
