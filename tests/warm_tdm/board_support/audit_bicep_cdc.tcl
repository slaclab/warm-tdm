# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
# Run with Vivado 2024.1 on a NEW checkpoint built with the BICEP XDC clock groups:
# vivado -mode batch -source audit_bicep_cdc.tcl -tclargs design.dcp output-dir
# Read-only design inspection. Reports do not waive CDC findings.
if {[llength $argv] != 2} {error "Usage: checkpoint.dcp output-dir"}
open_checkpoint [lindex $argv 0]
set auditDir [lindex $argv 1]
file mkdir $auditDir
# Fail on stale hierarchy or register-index selectors before collecting reports.
# Match the stage-zero selectors in BicepCore.xdc; later stages must stay timed.
set railPins [get_pins -hier -regexp {^.*/U_BoardStartup/U_RailSync/.*crossDomainSyncReg_reg\[[0-9]+\]\[0\]/D$}]
set alertPins [get_pins -hier -regexp {^.*/U_WarmTdmConfig_1/U_TempAlertSync/.*crossDomainSyncReg_reg\[0\]/D$}]
if {[llength $railPins] != 11 || [llength $alertPins] != 1} {
   error "Expected 11 rail and 1 temperature-alert stage-zero pins; found [llength $railPins] and [llength $alertPins]"
}
set endpoints [open $auditDir/status-input-endpoints.txt w]
puts $endpoints [join [concat $railPins $alertPins] \n]
close $endpoints
report_cdc -details -file $auditDir/cdc-details.rpt
report_exceptions -ignored -file $auditDir/ignored-exceptions.rpt
report_timing_summary -report_unconstrained -file $auditDir/timing.rpt
report_methodology -file $auditDir/methodology.rpt
write_xdc -force $auditDir/effective.xdc
report_clock_interaction -file $auditDir/clock-interaction.rpt
report_bus_skew -file $auditDir/bus-skew.rpt
# Clock groups intentionally remove inter-domain timing paths. A missing
# get_timing_paths result is therefore not a test for missing synchronization.
# Review CDC structures and any overridden XPM physical bounds in these reports.
puts "BICEP audit: review CDC and ignored IP bounds; report generation is not qualification"
close_design
