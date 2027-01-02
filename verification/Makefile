.DEFAULT_GOAL := sim
SIM ?= icarus
TOPLEVEL_LANG := verilog
VERILOG_SOURCES := $(abspath ../src/event_pkg.sv) $(abspath ../src/capture_engine.sv)
COCOTB_TOPLEVEL := capture_engine
COCOTB_TEST_MODULES := test_capture_engine
export PYTHONPATH := $(CURDIR)/unit:$(CURDIR):$(PYTHONPATH)

CHECKS := assertions overflow trace replay bank frontend host legacy lint elaborate preflight
.PHONY: $(CHECKS)
preflight: model lint elaborate decoder engine receiver assertions overflow trace replay bank frontend host legacy
	$(MAKE) sim
	$(MAKE) -C ../test sim

TOP_SOURCES := ../src/pin_frontend.sv ../src/spi_host.sv ../src/sram_bb.v ../src/event_buffer.sv ../src/instruction_decoder.sv ../src/execution_engine.sv ../src/receiver.sv ../src/replay_engine.sv ../src/assertion_engine.sv ../src/trace_capture.sv ../src/tt_um_erizeli_protocol_emulator.sv
lint:
	verilator --lint-only -Wall --top-module tt_um_erizeli_protocol_emulator $(TOP_SOURCES)

elaborate:
	yosys -q -p 'read_verilog -sv $(TOP_SOURCES); hierarchy -check -top tt_um_erizeli_protocol_emulator'

assertions:
	$(MAKE) sim COCOTB_TOPLEVEL=assertion_engine COCOTB_TEST_MODULES=test_assertions_rtl \
		VERILOG_SOURCES="$(abspath ../src/assertion_engine.sv)" \
		SIM_BUILD=sim_build/assertions COCOTB_RESULTS_FILE=sim_build/assertions/results.xml

overflow:
	$(MAKE) sim COCOTB_TOPLEVEL=assertion_engine COCOTB_TEST_MODULES=test_overflow \
		VERILOG_SOURCES="$(abspath ../src/assertion_engine.sv)" \
		SIM_BUILD=sim_build/overflow3 COCOTB_RESULTS_FILE=sim_build/overflow3/results.xml

trace:
	$(MAKE) sim COCOTB_TOPLEVEL=trace_capture COCOTB_TEST_MODULES=test_trace_rtl \
		VERILOG_SOURCES="$(abspath ../src/trace_capture.sv)" \
		SIM_BUILD=sim_build/trace COCOTB_RESULTS_FILE=sim_build/trace/results.xml

replay:
	$(MAKE) sim COCOTB_TOPLEVEL=replay_engine COCOTB_TEST_MODULES=test_replay_engine \
		VERILOG_SOURCES="$(abspath ../src/replay_engine.sv)" \
		SIM_BUILD=sim_build/replay COCOTB_RESULTS_FILE=sim_build/replay/results.xml

bank:
	$(MAKE) sim COCOTB_TOPLEVEL=event_buffer COCOTB_TEST_MODULES=test_event_buffer \
		VERILOG_SOURCES="$(abspath ../test/sram_model/RM_IHPSG13_1P_256x32_c2_bm_bist.v ../test/sram_model/RM_IHPSG13_1P_core_behavioral_bm_bist.v ../src/sram_bb.v ../src/event_buffer.sv)" \
		SIM_BUILD=sim_build/bank COCOTB_RESULTS_FILE=sim_build/bank/results.xml

frontend:
	$(MAKE) sim COCOTB_TOPLEVEL=pin_frontend COCOTB_TEST_MODULES=test_pin_frontend \
		VERILOG_SOURCES="$(abspath ../src/pin_frontend.sv)" \
		SIM_BUILD=sim_build/frontend COCOTB_RESULTS_FILE=sim_build/frontend/results.xml

host:
	$(MAKE) sim COCOTB_TOPLEVEL=spi_host COCOTB_TEST_MODULES=test_spi_host \
		VERILOG_SOURCES="$(abspath ../src/spi_host.sv)" \
		SIM_BUILD=sim_build/host COCOTB_RESULTS_FILE=sim_build/host/results.xml

legacy:
	$(MAKE) sim COCOTB_TOPLEVEL=legacy_capture COCOTB_TEST_MODULES=integration.test_tt_capture \
		VERILOG_SOURCES="$(abspath ../src/event_pkg.sv ../src/capture_engine.sv integration/legacy_capture.sv)" \
		SIM_BUILD=sim_build/legacy COCOTB_RESULTS_FILE=sim_build/legacy/results.xml

.PHONY: help model protocols decoder engine receiver
receiver:
	$(MAKE) sim COCOTB_TOPLEVEL=receiver COCOTB_TEST_MODULES=test_receiver_rtl \
		VERILOG_SOURCES=$(abspath ../src/receiver.sv) \
		SIM_BUILD=sim_build/receiver COCOTB_RESULTS_FILE=sim_build/receiver/results.xml
	$(MAKE) sim COCOTB_TOPLEVEL=engine_receiver_tb COCOTB_TEST_MODULES=integration.test_engine_receiver \
		VERILOG_SOURCES="$(abspath ../src/instruction_decoder.sv ../src/execution_engine.sv ../src/receiver.sv integration/engine_receiver_tb.sv)" \
		SIM_BUILD=sim_build/engine_receiver COCOTB_RESULTS_FILE=sim_build/engine_receiver/results.xml

engine:
	$(MAKE) sim COCOTB_TOPLEVEL=execution_engine COCOTB_TEST_MODULES=test_execution_engine \
		VERILOG_SOURCES="$(abspath ../src/instruction_decoder.sv ../src/execution_engine.sv)" \
		SIM_BUILD=sim_build/engine COCOTB_RESULTS_FILE=sim_build/engine/results.xml

decoder:
	$(MAKE) sim COCOTB_TOPLEVEL=instruction_decoder COCOTB_TEST_MODULES=test_instruction_decoder \
		VERILOG_SOURCES=$(abspath ../src/instruction_decoder.sv) SIM_BUILD=sim_build/decoder \
		COCOTB_RESULTS_FILE=sim_build/decoder/results.xml

model:
	python3 -m unittest -v test_instructions test_pins test_receiver test_assertions test_trace integration.test_protocols integration.test_capture_replay

protocols:
	python3 -m unittest -v integration.test_protocols

help:
	@echo "make -C verification preflight: run model, lint and RTL tests without synthesis"
	@echo "make -C verification receiver: check receiver RTL alone and with the engine"
	@echo "make -C verification engine: compare execution RTL with Python"
	@echo "make -C verification decoder: compare instruction RTL with Python"
	@echo "make -C verification protocols: run UART, SPI and I2C simulations"
	@echo "make -C verification model: run Python reference model tests"
	@echo "make -C verification: run capture-engine cocotb tests"
	@echo "make -C verification WAVES=1: also record waveforms"

ifneq ($(filter-out $(CHECKS) help model protocols decoder engine receiver,$(or $(MAKECMDGOALS),sim)),)
ifeq ($(SIM_BUILD),sim_build/overflow3)
COMPILE_ARGS := -Passertion_engine.WIDTH=3
endif
ifeq ($(SIM_BUILD),sim_build/bank)
COMPILE_ARGS := -DFUNCTIONAL -DSIM
endif
include cocotb.mk
endif
