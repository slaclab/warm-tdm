##############################################################################
## This file is part of 'warm-tdm'.
## It is subject to the license terms in the LICENSE.txt file found in the
## top-level directory of this distribution and at:
##    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
## No part of 'warm-tdm', including this file,
## may be copied, modified, propagated, or distributed except according to
## the terms contained in the LICENSE.txt file.
##############################################################################
# 1G coordinator ColumnBoard, floating-point (AdcDspFp) PID datapath
# (USE_FLOAT_PID_G=true). RING_ADDR_0_G=true with ETH_10G_G=false instantiates the
# 1G Ethernet core, so load WarmTdmCore_1g.xdc after the base WarmTdmCore.xdc.
source -quiet $::env(RUCKUS_DIR)/vivado_proc.tcl

loadRuckusTcl $::env(TOP_DIR)/submodules/surf
loadRuckusTcl $::env(TOP_DIR)/common/warm_tdm

loadConstraints -path $::env(TOP_DIR)/common/warm_tdm/xdc/WarmTdmCore.xdc
loadConstraints -path $::env(TOP_DIR)/common/warm_tdm/xdc/WarmTdmCore_1g.xdc
loadConstraints -path $::env(TOP_DIR)/common/warm_tdm/xdc/Rev1ColumnBoard.xdc
loadConstraints -path $::env(TOP_DIR)/common/warm_tdm/xdc/WarmTdmCoreSfp.xdc

set_property top {ColumnBoard} [get_filesets {sources_1}]

set_property generic "BOARD_TYPE_G=REV1_C [get_property generic [current_fileset]] RING_ADDR_0_G=true ETH_10G_G=false GEN_ADC_FILTER_G=false GEN_PID_DEBUG_G=false RSSI_WINDOW_ADDR_SIZE_G=2 ROW_ADDR_BITS_G=6 USE_FLOAT_PID_G=true" [current_fileset]

set_property strategy Power_DefaultOpt [get_runs impl_1]
