##############################################################################
## This file is part of 'Warm TDM'.
## It is subject to the license terms in the LICENSE.txt file found in the 
## top-level directory of this distribution and at: 
##    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html. 
## No part of 'Warm TDM', including this file, 
## may be copied, modified, propagated, or distributed except according to 
## the terms contained in the LICENSE.txt file.
##############################################################################
create_clock -name timingRxClk -period 8.000 [get_ports {timingRxClkP}]
create_clock -name gtRefClk0 -period 4.000 [get_ports {gtRefClk0P}]
create_clock -name gtRefClk1 -period 6.400 [get_ports {gtRefClk1P}]


create_generated_clock -name fabRefClk0 [get_pins {U_Application/U_WarmTdmCore_1/U_ClockDist_1/U_IBUFDS_GTE2_0/ODIV2}]

create_generated_clock -name axilClk [get_pins {U_Application/U_WarmTdmCore_1/U_PgpEthCore_1/GEN_PGP.U_PgpCore_1/ClockManager7_Inst/MmcmGen.U_Mmcm/CLKOUT0}]
create_generated_clock -name pgpClk [get_pins {U_Application/U_WarmTdmCore_1/U_PgpEthCore_1/GEN_PGP.U_PgpCore_1/ClockManager7_Inst/MmcmGen.U_Mmcm/CLKOUT1}]

create_generated_clock -name dnaDivClk [get_pins U_Application/U_WarmTdmCore_1/U_WarmTdmCommon_1/U_AxiVersion_1/GEN_DEVICE_DNA.DeviceDna_1/GEN_7SERIES.DeviceDna7Series_Inst/BUFR_Inst/O]
create_generated_clock -name icapClk [get_pins U_Application/U_WarmTdmCore_1/U_WarmTdmCommon_1/U_AxiVersion_1/GEN_ICAP.Iprog_1/GEN_7SERIES.Iprog7Series_Inst/DIVCLK_GEN.BUFR_ICPAPE2/O]

create_generated_clock -name idelayClk [get_pins {U_Application/U_WarmTdmCore_1/U_Timing_1/U_MMCM_IDELAY/MmcmGen.U_Mmcm/CLKOUT0}]

create_generated_clock -name timingTxBitClk  [get_pins {U_Application/U_WarmTdmCore_1/U_Timing_1/U_TimingTx_1/U_ClockManager7_1/PllGen.U_Pll/CLKOUT0}]
create_generated_clock -name timingTxWordClk [get_pins {U_Application/U_WarmTdmCore_1/U_Timing_1/U_TimingTx_1/U_ClockManager7_1/PllGen.U_Pll/CLKOUT1}]

create_generated_clock -name timingRxBitClk  [get_pins {U_Application/U_WarmTdmCore_1/U_Timing_1/U_TimingRx_1/U_ClockManager7_1/PllGen.U_Pll/CLKOUT0}]
create_generated_clock -name timingRxWordClk [get_pins {U_Application/U_WarmTdmCore_1/U_Timing_1/U_TimingRx_1/U_ClockManager7_1/PllGen.U_Pll/CLKOUT1}]

# Independent reference families. Keep each serializer's bit/word clocks
# together so source-synchronous paths remain timed.
set_clock_groups -asynchronous \
    -group [get_clocks -include_generated_clocks gtRefClk0] \
    -group [get_clocks -include_generated_clocks gtRefClk1] \
    -group [get_clocks -include_generated_clocks timingRxClk]

# These interfaces use SURF CDC blocks even where clocks share a reference.
# Do not include all axilClk descendants here: DNA/ICAP are separate domains.
set_clock_groups -asynchronous \
    -group [get_clocks axilClk] \
    -group [get_clocks pgpClk] \
    -group [get_clocks {timingTxBitClk timingTxWordClk}] \
    -group [get_clocks -include_generated_clocks dnaDivClk] \
    -group [get_clocks icapClk]

# Asynchronous physical status inputs have no launch clock. End their
# exceptions at the first SURF synchronizer stage; later stages remain timed.
# SynchronizerVector registers are indexed [rail][stage]; select stage zero
# for every rail. The scalar temperature synchronizer has only [stage].
set_false_path -from [get_ports {railGood*}] \
    -to [get_pins -hier -regexp {^.*/U_BoardStartup/U_RailSync/.*crossDomainSyncReg_reg\[[0-9]+\]\[0\]/D$}]
set_false_path -from [get_ports tempAlertL] \
    -to [get_pins -hier -regexp {^.*/U_WarmTdmConfig_1/U_TempAlertSync/.*crossDomainSyncReg_reg\[0\]/D$}]
