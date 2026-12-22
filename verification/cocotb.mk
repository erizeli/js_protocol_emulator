# Both test directories live directly under the repository root.
# Use the local virtual environment when present, otherwise use CI's PATH.
ifneq ($(wildcard ../.venv/bin/cocotb-config),)
COCOTB_CONFIG ?= ../.venv/bin/cocotb-config
override PYTHON_BIN := $(abspath ../.venv/bin/python)
export PATH := $(abspath ../.venv/bin):$(PATH)
else
COCOTB_CONFIG ?= cocotb-config
endif
include $(shell $(COCOTB_CONFIG) --makefiles)/Makefile.sim
