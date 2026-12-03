##############################################################################
## This file is part of 'warm-tdm'.
## It is subject to the license terms in the LICENSE.txt file found in the
## top-level directory of this distribution and at:
##    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
## No part of 'warm-tdm', including this file,
## may be copied, modified, propagated, or distributed except according to
## the terms contained in the LICENSE.txt file.
##############################################################################
# 10G coordinator ColumnBoard, floating-point (AdcDspFp) PID datapath
# (USE_FLOAT_PID_G=true). RING_ADDR_0_G=true with ETH_10G_G=true instantiates the
# 10G Ethernet core, so load WarmTdmCore_10g.xdc after the base WarmTdmCore.xdc.
# Unlike the 1G targets, this leaves GEN_ADC_FILTER_G/GEN_PID_DEBUG_G/
# RSSI_WINDOW_ADDR_SIZE_G/ROW_ADDR_BITS_G at their ColumnBoard entity defaults.
source -quiet $::env(RUCKUS_DIR)/vivado_proc.tcl

loadRuckusTcl $::env(TOP_DIR)/submodules/surf
loadRuckusTcl $::env(TOP_DIR)/common/warm_tdm

loadConstraints -path $::env(TOP_DIR)/common/warm_tdm/xdc/WarmTdmCore.xdc
loadConstraints -path $::env(TOP_DIR)/common/warm_tdm/xdc/WarmTdmCore_10g.xdc
loadConstraints -path $::env(TOP_DIR)/common/warm_tdm/xdc/ColumnRev1Board.xdc
loadConstraints -path $::env(TOP_DIR)/common/warm_tdm/xdc/WarmTdmCoreSfp.xdc

set_property top {ColumnBoard} [get_filesets {sources_1}]

set_property generic "BOARD_TYPE_G=REV1_C [get_property generic [current_fileset]] RING_ADDR_0_G=true ETH_10G_G=true USE_FLOAT_PID_G=true" [current_fileset]

set_property strategy Performance_ExplorePostRoutePhysOpt [get_runs impl_1]
