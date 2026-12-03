##############################################################################
## This file is part of 'warm-tdm'.
## It is subject to the license terms in the LICENSE.txt file found in the
## top-level directory of this distribution and at:
##    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
## No part of 'warm-tdm', including this file,
## may be copied, modified, propagated, or distributed except according to
## the terms contained in the LICENSE.txt file.
##############################################################################
# One resolved configuration supplies all structural settings.
source -quiet $::env(RUCKUS_DIR)/vivado_proc.tcl
foreach obsolete {LOAD USE_FLOAT_PID ETH_10G SIM_PGP_RING VARIATION_SEED TES_CURRENT_SCALE} {
   if {[info exists ::env($obsolete)]} {
      error "$obsolete is obsolete for WarmTdmSystemSim; select SIM_CONFIG instead"
   }
}
loadRuckusTcl $::env(TOP_DIR)/submodules/surf
# The pinned SURF I2C loader applies VHDL 2008 to its mixed-language RTL
# directory. Restore the SystemVerilog type before Vivado checks syntax.
set_property file_type SystemVerilog [get_files -all "$::env(TOP_DIR)/submodules/surf/protocols/i2c/rtl/*.sv"]
loadRuckusTcl $::env(TOP_DIR)/common/warm_tdm
loadSource -lib warm_tdm -sim_only -path "$::env(OUT_DIR)/WarmTdmSystemSimConfigPkg.vhd" -fileType "VHDL 2008"
loadSource -lib warm_tdm -sim_only -dir "$::env(PROJ_DIR)/tb" -fileType "VHDL 2008"
set_property top {ColumnBoard} [get_filesets sources_1]
set_property top {WarmTdmSystemSim} [get_filesets sim_1]
