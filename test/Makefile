# Tiny Tapeout RTL and gate-level entry point. Test sources live under verification/.

# defaults
.DEFAULT_GOAL := sim
SIM ?= icarus
FST ?= -fst
TOPLEVEL_LANG ?= verilog
SRC_DIR = $(abspath ../src)
PROJECT_SOURCES = pin_frontend.sv spi_host.sv sram_bb.v event_buffer.sv instruction_decoder.sv execution_engine.sv receiver.sv replay_engine.sv assertion_engine.sv trace_capture.sv tt_um_erizeli_protocol_emulator.sv

# Behavioral model of the IHP SRAM macro (RTL and gate-level simulation).
# -DSIM skips the black-box declaration in src/sram_bb.v.
SRAM_MODEL = $(CURDIR)/sram_model/RM_IHPSG13_1P_256x32_c2_bm_bist.v $(CURDIR)/sram_model/RM_IHPSG13_1P_core_behavioral_bm_bist.v

.PHONY: synth
synth:
	yosys -p 'read_verilog -sv $(addprefix $(SRC_DIR)/,$(PROJECT_SOURCES)); synth -top tt_um_erizeli_protocol_emulator; check -assert'

ifneq ($(MAKECMDGOALS),synth)

VERILOG_SOURCES += $(SRAM_MODEL)
COMPILE_ARGS    += -DFUNCTIONAL -DSIM

ifneq ($(GATES),yes)

# RTL simulation:
SIM_BUILD				= sim_build/rtl
VERILOG_SOURCES += $(addprefix $(SRC_DIR)/,$(PROJECT_SOURCES))

else

# Gate level simulation:
SIM_BUILD				= sim_build/gl
COMPILE_ARGS    += -DGL_TEST
# Cell models for the PDK in $(PDK) (ihp-sg13cmos5l or ihp-sg13g2), e.g. sg13cmos5l_stdcell.v
PDK ?= ihp-sg13cmos5l
PDK_CELL_PREFIX = $(patsubst ihp-%,%,$(PDK))
PDK_LIBS_REF = $(PDK_ROOT)/$(PDK)/libs.ref
VERILOG_SOURCES += $(PDK_LIBS_REF)/$(PDK_CELL_PREFIX)_io/verilog/$(PDK_CELL_PREFIX)_io.v
# Newer PDK versions ship the UDP (user-defined primitive) models in a separate file
VERILOG_SOURCES += $(wildcard $(PDK_LIBS_REF)/$(PDK_CELL_PREFIX)_stdcell/verilog/$(PDK_CELL_PREFIX)_udp.v)
VERILOG_SOURCES += $(PDK_LIBS_REF)/$(PDK_CELL_PREFIX)_stdcell/verilog/$(PDK_CELL_PREFIX)_stdcell.v

# this gets copied in by the GDS action workflow
VERILOG_SOURCES += $(CURDIR)/gate_level_netlist.v

endif

# Allow sharing configuration between design and testbench via `include`:
COMPILE_ARGS 		+= -I$(SRC_DIR)

# Include the testbench sources:
VERILOG_SOURCES += $(abspath ../verification/integration/tt_tb.v)
COCOTB_TOPLEVEL = tb

# List test modules to run, separated by commas and without the .py suffix:
export PYTHONPATH := $(abspath ../verification/integration):$(abspath ../verification):$(PYTHONPATH)
COCOTB_TEST_MODULES = test_tt_protocol

# include cocotb's make rules to take care of the simulator setup
include ../verification/cocotb.mk
endif
