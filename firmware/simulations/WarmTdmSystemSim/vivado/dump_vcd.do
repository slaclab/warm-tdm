# VCS UCLI script to dump FSDB for Vivado power estimation
#
# Usage (requires simv linked with Verdi, which this build already is):
#   ./simv_debug -ucli -do dump_vcd.do
#
# This dumps switching activity for the ColumnFpgaBoard instance only.
#
# After running, convert FSDB to VCD:
#   fsdb2vcd WarmTdmSystemSim_column.fsdb -o WarmTdmSystemSim_column.vcd

# Use FSDB (Verdi native format - works without -debug_access on compile)
fsdbDumpfile "WarmTdmSystemSim_column.fsdb"
fsdbDumpvars 0 /WARMTDMSYSTEMSIM/GEN_COL_BOARDS(0)/GEN_REV1/U_REV1COLUMNBOARDSIM/U_DUT

# Run for 3ms of steady-state activity (reset releases at ~6us)
run 3ms
