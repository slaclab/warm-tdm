# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.

# Development scaffold: complete initialization and clock qualification before loading.
source $::env(RUCKUS_PROC_TCL)
loadRuckusTcl $::env(TOP_DIR)/submodules/surf
loadRuckusTcl $::env(TOP_DIR)/common/warm_tdm
loadConstraints -path $::env(TOP_DIR)/common/warm_tdm/xdc/BicepCore.xdc
loadConstraints -path $::env(TOP_DIR)/common/warm_tdm/xdc/BicepRowBoard.xdc
set_property top {BicepRowBoard} [get_filesets {sources_1}]
set_property generic "[get_property generic [current_fileset]] PWR_SYNC_INIT_G=3'b110 ROW_ADDR_BITS_G=7" [current_fileset]
