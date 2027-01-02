`default_nettype none
module tt_um_erizeli_protocol_emulator (
    input wire [7:0] ui_in,
    output wire [7:0] uo_out,
    input wire [7:0] uio_in,
    output wire [7:0] uio_out, uio_oe,
    input wire ena, clk, rst_n
);
  wire reset_n = rst_n && ena;
  wire [15:0] synced;
  pin_frontend frontend (
      .clk(clk), .rst_n(reset_n), .async_pins({ui_in[2:0], ui_in[7:3], uio_in}),
      .pins(synced)
  );
  wire [12:0] pins = synced[12:0];
  wire miso, wr, reading;
  wire [7:0] cmd, addr, waddr;
  wire [31:0] wdata;
  logic [31:0] rdata;
  spi_host host (
      .clk(clk), .rst_n(reset_n), .cs_n(synced[15]), .sclk(synced[14]),
      .mosi(synced[13]), .miso(miso), .command(cmd), .addr(addr),
      .write_valid(wr), .write_addr(waddr), .write_data(wdata),
      .read_data(rdata), .reading(reading)
  );

  // 0..7: datapath settings. 8..23: four assertion descriptors.
  logic [31:0] cfg [0:23];
  logic [8:0] length;
  logic busy, replay, rejected, validated;
  wire control = wr && cmd == 1 && waddr == 8'hff;
  wire launch = control && wdata[2:0] == 1;
  wire restart = control && wdata[2:0] == 2;
  wire stop = control && wdata[2:0] == 3;
  wire manual_freeze = control && wdata[2:0] == 4;
  wire start = !busy && ((launch && length != 0 && wdata[16:8] == length) ||
                        (restart && validated));
  wire use_replay = cfg[0][7];
  wire hold_last = cfg[0][6];
  wire [5:0] idle = cfg[0][5:0];
  wire config_write = wr && cmd == 1 && waddr < 24;
  wire load = wr && cmd == 2;
  wire accept_word = load && !busy && (waddr == 0 || {1'b0,waddr} == length);

  wire [31:0] program_data;
  wire fetch, replay_fetch, engine_active, replay_active, engine_done, replay_done;
  wire [7:0] fetch_addr, replay_addr;
  wire [7:0] driven, enables, replay_out, replay_oe;
  wire [5:0] stimulus;
  wire [8:0] pc;
  wire [2:0] fault;
  wire replay_invalid, engine_end, replay_end;
  wire sample_valid, sample_bit, sample_clear, sample_compare;
  wire marker_valid, result_valid, mismatch, byte_valid, mismatch_event;
  wire [7:0] marker_id, byte_value;
  wire halt, trigger;
  wire [3:0] failures, first_mask, overflow;
  wire [1:0] first_slot;
  wire [2:0] first_reason;
  wire [39:0] first_time;
  logic [39:0] timestamp;
  logic rolled, trigger_pin;
  logic [7:0] last_byte;
  logic received, compared, last_mismatch;
  wire frozen, triggered, trace_write;
  wire [1:0] freeze_reason;
  wire [7:0] trace_addr, initial_value;
  wire [8:0] count;
  wire [39:0] newest;
  wire [31:0] trace_data, trace_read;
  wire active = replay ? replay_active : engine_active;
  wire done = replay ? replay_done : engine_done;
  wire ending = replay ? replay_end : engine_end;
  wire tick = busy && (active || (done && triggered && !frozen));
  wire capture_tick = tick || (busy && stop && !done);
  wire program_read = (start ? use_replay : replay) ? replay_fetch : fetch;
  wire [7:0] program_addr = (start ? use_replay : replay) ? replay_addr : fetch_addr;

  event_buffer program_bank (
      .clk(clk), .en(accept_word || program_read), .write_en(accept_word),
      .addr(accept_word ? waddr : program_addr), .write_data(wdata), .read_data(program_data)
  );
  execution_engine engine (
      .clk(clk), .rst_n(reset_n), .start(start && !use_replay), .stop(stop),
      .assertion_halt(halt), .program_length(length), .expected_length(length),
      .hold_last(hold_last), .idle_value(idle), .pins(pins),
      .slot_pins(cfg[1][15:0]), .slot_offsets(cfg[2]),
      .result_valid(result_valid), .mismatch(mismatch),
      .read_en(fetch), .read_addr(fetch_addr), .read_data(program_data),
      .executing(engine_active), .pc(pc), .halted(engine_done), .finishing(engine_end),
      .fault(fault), .outputs(driven), .enables(enables), .stimulus(stimulus),
      .sample_valid(sample_valid), .sample_bit(sample_bit),
      .sample_compare(sample_compare), .sample_clear(sample_clear),
      .marker_valid(marker_valid), .marker_id(marker_id)
  );
  replay_engine player (
      .clk(clk), .rst_n(reset_n), .start(start && use_replay), .stop(stop),
      .assertion_halt(halt), .hold_last(hold_last), .length(length),
      .baseline(cfg[7][7:0]), .drive_mask(cfg[7][15:8]), .read_data(program_data),
      .read_en(replay_fetch), .read_addr(replay_addr), .outputs(replay_out),
      .enables(replay_oe), .executing(replay_active), .halted(replay_done),
      .finishing(replay_end), .invalid(replay_invalid)
  );
  receiver rx (
      .clk(clk), .rst_n(reset_n), .start(start), .sample_valid(sample_valid),
      .sample_bit(sample_bit), .sample_compare(sample_compare), .sample_clear(sample_clear),
      .lsb_first(cfg[0][8]), .auto_compare(cfg[0][9]), .expected(cfg[3][7:0]),
      .compare_mask(cfg[3][15:8]), .byte_valid(byte_valid), .byte_value(byte_value),
      .mismatch_event(mismatch_event), .result_valid(result_valid), .mismatch(mismatch)
  );

  wire [511:0] rules;
  for (genvar i=0; i<16; i=i+1) begin : configs
    assign rules[32*i +: 32] = cfg[8+i];
  end
  assertion_engine monitor (
      .clk(clk), .rst_n(reset_n), .start(start), .tick(tick), .pins(pins),
      .marker_valid(marker_valid), .marker_id(marker_id), .byte_valid(byte_valid),
      .mismatch_event(mismatch_event), .timestamp(timestamp), .rules(rules),
      .failures(failures), .halt(halt), .trigger(trigger), .first_mask(first_mask),
      .first_time(first_time), .first_slot(first_slot), .first_reason(first_reason),
      .overflow(overflow)
  );
  trace_capture recorder (
      .clk(clk), .rst_n(reset_n), .start(start), .tick(capture_tick),
      .trigger(trigger), .freeze(ending || stop || manual_freeze),
      .pins(pins), .channels(cfg[4]), .post_limit(cfg[5][8:0]),
      .timeout_cycles(cfg[6][23:0]), .timestamp(timestamp), .write_en(trace_write),
      .write_addr(trace_addr), .write_data(trace_data), .valid_count(count),
      .initial_value(initial_value), .newest_time(newest), .frozen(frozen),
      .triggered(triggered), .freeze_reason(freeze_reason)
  );
  wire read_trace = reading && cmd == 8'h82 && frozen &&
                    (count[8] || addr < count[7:0]);
  event_buffer trace_bank (
      .clk(clk), .en(trace_write || read_trace), .write_en(trace_write),
      .addr(trace_write ? trace_addr : addr), .write_data(trace_data), .read_data(trace_read)
  );

  // Reject invalid configuration and writes during a live or post-trigger run.
  wire invalid_setting = (waddr == 5 && wdata > 256) ||
                         (waddr == 6 && (wdata == 0 || |wdata[31:24])) ||
                         (waddr >= 8 && waddr[1:0] == 0 &&
                          wdata[25:24] == 1 && wdata[23:0] == 0);
  integer k;
  always_ff @(posedge clk) begin
    if (!reset_n) begin
      for (k=0; k<24; k=k+1) cfg[k] <= 0;
      cfg[1] <= 32'h0000ffff;
      cfg[3] <= 32'h0000ff00;
      cfg[4] <= 32'h76543210;
      cfg[6] <= 1;
      length <= 0;
      busy <= 0;
      validated <= 0;
      replay <= 0;
      rejected <= 0;
    end else begin
      if (busy && done && frozen) busy <= 0;
      if (start) begin
        busy <= 1;
        replay <= use_replay;
        rejected <= 0;
        validated <= 1;
      end else if (accept_word) begin
        length <= {1'b0,waddr} + 1'b1;
        validated <= 0;
      end else if (config_write && !busy && !invalid_setting) begin
        cfg[waddr[4:0]] <= wdata;
        if (waddr == 0 && wdata[7] != cfg[0][7]) validated <= 0;
      end else if (wr && !(stop || manual_freeze)) begin
        rejected <= 1;
      end
    end
  end

  always_ff @(posedge clk) begin
    if (!reset_n || start) begin
      timestamp <= 0;
      rolled <= 0;
      trigger_pin <= 0;
      received <= 0;
      compared <= 0;
      last_byte <= 0;
      last_mismatch <= 0;
    end else begin
      trigger_pin <= trigger;
      if (tick) begin
        timestamp <= timestamp + 1'b1;
        if (&timestamp) rolled <= 1;
      end
      if (byte_valid) begin
        received <= 1;
        last_byte <= byte_value;
      end
      if (result_valid) begin
        compared <= 1;
        last_mismatch <= mismatch;
      end
    end
  end

  always @* begin
    rdata = 0;
    if (read_trace) rdata = trace_read;
    else if (cmd == 8'h81) begin
      if (addr < 24) rdata = cfg[addr[4:0]];
      else case (addr)
        8'h80: rdata = {length, 6'b0, overflow, first_mask, rolled, rejected,
                        replay, triggered, frozen, done, busy, validated, trigger_pin};
        8'h81: rdata = {20'b0, replay ? 9'b0 : pc,
                        replay ? {2'b0,replay_invalid} : fault};
        8'h82: rdata = {21'b0, compared, last_mismatch, received, last_byte};
        8'h83: rdata = {5'b0, freeze_reason, initial_value,
                        count[8] ? trace_addr : 8'b0, count};
        8'h84: rdata = newest[31:0];
        8'h85: rdata = first_time[31:0];
        8'h86: rdata = {11'b0, first_reason, first_slot, first_time[39:32], newest[39:32]};
        default: rdata = 0;
      endcase
    end
  end

  assign uio_out = replay ? replay_out : driven;
  assign uio_oe = !reset_n ? 8'b0 : replay ? replay_oe : enables;
  assign uo_out = !reset_n ? 8'b0 : {trigger_pin, replay ? idle : stimulus, miso};
  wire _unused = &{1'b0, failures};
endmodule
`default_nettype wire
