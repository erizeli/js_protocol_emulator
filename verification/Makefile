.DEFAULT_GOAL := sim
SIM ?= icarus
TOPLEVEL_LANG := verilog
VERILOG_SOURCES := $(abspath ../src/event_pkg.sv) $(abspath ../src/capture_engine.sv)
COCOTB_TOPLEVEL := capture_engine
COCOTB_TEST_MODULES := test_capture_engine
export PYTHONPATH := $(CURDIR)/unit:$(CURDIR):$(PYTHONPATH)

.PHONY: help model protocols decoder
decoder:
	$(MAKE) sim COCOTB_TOPLEVEL=instruction_decoder COCOTB_TEST_MODULES=test_instruction_decoder \
		VERILOG_SOURCES=$(abspath ../src/instruction_decoder.sv) SIM_BUILD=sim_build/decoder \
		COCOTB_RESULTS_FILE=sim_build/decoder/results.xml

model:
	python3 -m unittest -v test_instructions test_pins test_receiver test_assertions test_trace integration.test_protocols

protocols:
	python3 -m unittest -v integration.test_protocols

help:
	@echo "make -C verification decoder: compare instruction RTL with Python"
	@echo "make -C verification protocols: run UART, SPI and I2C simulations"
	@echo "make -C verification model: run Python reference model tests"
	@echo "make -C verification: run capture-engine cocotb tests"
	@echo "make -C verification WAVES=1: also record waveforms"

ifneq ($(filter-out help model protocols decoder,$(or $(MAKECMDGOALS),sim)),)
include cocotb.mk
endif
