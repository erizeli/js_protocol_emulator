`timescale 1ns/1ps
`default_nettype none

// Tiny Tapeout bring-up pinout. All sample and control inputs are synchronous.
module tt_um_erizeli_protocol_emulator (
  input  wire [7:0] ui_in,
  output wire [7:0] uo_out,
  input  wire [7:0] uio_in,
  output wire [7:0] uio_out,
  output wire [7:0] uio_oe,
  input  wire       ena,
  input  wire       clk,
  input  wire       rst_n
);
  wire [1:0] initial_value;

  capture_engine capture (
    .clk(clk),
    .rst_n(rst_n),
    .pins(ui_in[1:0]),
    .start(ui_in[2]),
    .stop(ui_in[3]),
    .event_ready(ui_in[4]),
    .event_delta(uo_out),
    .event_value(uio_out[1:0]),
    .event_mask(uio_out[3:2]),
    .event_valid(uio_out[4]),
    .active(uio_out[5]),
    .overflow(uio_out[6]),
    .initial_value(initial_value)
  );

  // Only drive the seven status/data pins while selected. Leave UIO7 free.
  assign uio_oe = {1'b0, {7{ena}}};
  assign uio_out[7] = 1'b0;
  wire _unused = &{1'b0, ui_in[7:5], uio_in, initial_value};
endmodule

`default_nettype wire
