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
loadConstraints -path $::env(TOP_DIR)/common/warm_tdm/xdc/BicepAdc.xdc
loadConstraints -path $::env(TOP_DIR)/common/warm_tdm/xdc/BicepCore_1g.xdc
loadConstraints -path $::env(TOP_DIR)/common/warm_tdm/xdc/BicepColumnBoard.xdc
loadConstraints -path $::env(TOP_DIR)/common/warm_tdm/xdc/WarmTdmCoreSfp.xdc
set_property top {BicepColumnBoard} [get_filesets {sources_1}]
set_property generic "[get_property generic [current_fileset]] RING_ADDR_0_G=true ETH_10G_G=false PWR_SYNC_INIT_G=3'b110 ROW_ADDR_BITS_G=7 USE_FLOAT_PID_G=false GEN_PID_DEBUG_G=false GEN_ADC_FILTER_G=false RSSI_WINDOW_ADDR_SIZE_G=2" [current_fileset]
