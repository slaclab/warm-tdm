# Warm TDM; subject to LICENSE.txt in the repository root.
# Supply the exact routed candidate and its matching simulation activity.
if {$argc != 2} {
   error "Usage: vivado -mode batch -source run_saif_power.tcl -tclargs <routed_dcp> <saif_file>"
}
set dcp_file [file normalize [lindex $argv 0]]
set saif_file [file normalize [lindex $argv 1]]
set report_file "[file rootname $dcp_file]_power_saif.rpt"
open_checkpoint $dcp_file
read_saif $saif_file -strip_path {WARMTDMSYSTEMSIM/GEN_COL_BOARDS(0)/GEN_REV1/U_REV1COLUMNBOARDSIM/U_DUT}
report_power -file $report_file -advisory
close_design
exit 0
