# Makefile
# See https://docs.cocotb.org/en/stable/quickstart.html for more info

# defaults
SIM ?= icarus
FST ?= -fst # Use more efficient FST format
TOPLEVEL_LANG ?= verilog
SRC_DIR := $(abspath $(CURDIR)/../src)
PROJECT_SOURCES := tpu_generated.v
export PYTHONPATH := $(abspath $(CURDIR)/..)$(if $(PYTHONPATH),:$(PYTHONPATH))

ifneq ($(GATES),yes)

# RTL simulation:
SIM_BUILD		 = sim_build/rtl
VERILOG_SOURCES += $(addprefix $(SRC_DIR)/,$(PROJECT_SOURCES))

else

# Gate level simulation:
SIM_BUILD		 = sim_build/gl
COMPILE_ARGS    += -DGL_TEST
COMPILE_ARGS    += -DFUNCTIONAL
COMPILE_ARGS    += -DUSE_POWER_PINS
COMPILE_ARGS    += -DSIM
COMPILE_ARGS    += -DUNIT_DELAY=\#1
VERILOG_SOURCES += $(PDK_ROOT)/sky130A/libs.ref/sky130_fd_sc_hd/verilog/primitives.v
VERILOG_SOURCES += $(PDK_ROOT)/sky130A/libs.ref/sky130_fd_sc_hd/verilog/sky130_fd_sc_hd.v

# this gets copied in by the GDS action workflow
VERILOG_SOURCES += $(CURDIR)/gate_level_netlist.v

endif

# Allow sharing configuration between design and testbench via `include`:
COMPILE_ARGS += -I$(SRC_DIR)

# Include the testbench sources:
VERILOG_SOURCES += $(CURDIR)/tb.sv
TOPLEVEL = tb

# List test modules to run, separated by commas and without the .py suffix:
COCOTB_TEST_MODULES = test

# include cocotb's make rules to take care of the simulator setup
include $(shell cocotb-config --makefiles)/Makefile.sim

# Block-level regressions run on RTL. Keep each simulator build and XML distinct.
UNIT_TESTS := fp8_mul fp32_add pe vpu
UNIT_TARGETS := $(addprefix unit-,$(UNIT_TESTS))
.PHONY: unit $(UNIT_TARGETS)
unit: $(UNIT_TARGETS)

$(UNIT_TARGETS): unit-%:
	$(MAKE) sim GATES=no TOPLEVEL=$* COCOTB_TEST_MODULES=test_$* \
	    SIM_BUILD=sim_build/unit/$* COCOTB_RESULTS_FILE=sim_build/unit/$*/results.xml
	python3 -m cocotb_tools.check_results sim_build/unit/$*/results.xml
