# This file is part of Warm TDM; see LICENSE.txt.
SIM_CONFIG ?= configs/rev1-basic.yaml
SIM_PYTHON ?= python3
override SIM_CONFIG := $(abspath $(SIM_CONFIG))
export SIM_CONFIG
SIM_RESOLVER := $(abspath ../../../software/python/warm_tdm_sim/config.py)
SIM_DIGEST := $(shell $(SIM_PYTHON) "$(SIM_RESOLVER)" "$(SIM_CONFIG)" --digest-only)
ifeq ($(SIM_DIGEST),)
$(error Simulation configuration resolution failed)
endif
# A different source/configuration identity cannot reuse a compiled simulator.
override PROJECT := WarmTdmSystemSim-$(SIM_DIGEST)
export PROJECT
export GIT_BYPASS = 1
export REMOVE_UNUSED_CODE = 0
export PRJ_VERSION = 0x00000001
export PRJ_PART = XC7K325TFFG676-2
target: vcs
include ../../submodules/ruckus/system_vivado.mk

.PHONY: sim_config
dir: sim_config
sim_config:
	$(SIM_PYTHON) "$(SIM_RESOLVER)" "$(SIM_CONFIG)" --out "$(OUT_DIR)"
