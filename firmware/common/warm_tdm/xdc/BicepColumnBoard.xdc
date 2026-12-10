##############################################################################
## This file is part of 'Warm TDM'.
## It is subject to the license terms in the LICENSE.txt file found in the
## top-level directory of this distribution and at:
##    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
## No part of 'Warm TDM', including this file,
## may be copied, modified, propagated, or distributed except according to
## the terms contained in the LICENSE.txt file.
##############################################################################

# October 2026 carrier, SD-261-704-03 rev 00.
# Pin/net provenance: docs/reference/bicep-fpga-pins.csv.
# Clock constraints are loaded separately from BicepCore.xdc and BicepAdc.xdc.


# MGT Mapping
# Clocks
set_property -dict { PACKAGE_PIN H6 } [get_ports { gtRefClk0P }];
set_property -dict { PACKAGE_PIN H5 } [get_ports { gtRefClk0N }];
set_property -dict { PACKAGE_PIN K6 } [get_ports { gtRefClk1P }];
set_property -dict { PACKAGE_PIN K5 } [get_ports { gtRefClk1N }];

# PGP ring - active lane 0 uses the schematic GT timing connection.
# The unused PGP lane has no top-level ports.
set_property -dict { PACKAGE_PIN N4 } [get_ports { pgpRxP[0] }];
set_property -dict { PACKAGE_PIN N3 } [get_ports { pgpRxN[0] }];
set_property -dict { PACKAGE_PIN M2 } [get_ports { pgpTxP[0] }];
set_property -dict { PACKAGE_PIN M1 } [get_ports { pgpTxN[0] }];

# IO Timing
# Ports use native FPGA P/N polarity. The schematic RX clock nets are reversed:
# AA4 (P) carries TIMING_RX_CLK_N; AB4 (N) carries TIMING_RX_CLK_P.
# TIMING_RX_CLK_INVERT_G=true selects 180-degree receiver PLL outputs (UG472 Table 3-8).
set_property -dict { PACKAGE_PIN AA4  IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { timingRxClkP }];
set_property -dict { PACKAGE_PIN AB4  IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { timingRxClkN }];
set_property -dict { PACKAGE_PIN W1   IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { timingRxDataP }];
set_property -dict { PACKAGE_PIN Y1   IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { timingRxDataN }];
set_property -dict { PACKAGE_PIN U7   IOSTANDARD LVDS } [get_ports { timingTxClkP }];
set_property -dict { PACKAGE_PIN V6   IOSTANDARD LVDS } [get_ports { timingTxClkN }];
set_property -dict { PACKAGE_PIN V4   IOSTANDARD LVDS } [get_ports { timingTxDataP }];
set_property -dict { PACKAGE_PIN W4   IOSTANDARD LVDS } [get_ports { timingTxDataN }];

# SFP transceiver serial pins (sfp0Tx*/sfp0Rx*) are GT sites, valid only when
# the Ethernet GT drives them. They live in WarmTdmCoreSfp.xdc, loaded only
# from Ethernet (RING_ADDR_0_G) targets, as on the legacy carrier.

# ADC
# RTL data indices are [lane][channel]; schematic nets are ADC_CH_channel_lane.
# ADC lane 0: frame/data clocks and differential data pairs
set_property -dict { PACKAGE_PIN AA17 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcFClkP[0] }];
set_property -dict { PACKAGE_PIN AA18 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcFClkN[0] }];
set_property -dict { PACKAGE_PIN AB16 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcDClkP[0] }];
set_property -dict { PACKAGE_PIN AC16 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcDClkN[0] }];

set_property -dict { PACKAGE_PIN AE17 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChP[0][0] }];
set_property -dict { PACKAGE_PIN AF17 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChN[0][0] }];
set_property -dict { PACKAGE_PIN AE18 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChP[0][1] }];
set_property -dict { PACKAGE_PIN AF18 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChN[0][1] }];
set_property -dict { PACKAGE_PIN AF19 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChP[0][2] }];
set_property -dict { PACKAGE_PIN AF20 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChN[0][2] }];
set_property -dict { PACKAGE_PIN AA14 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChP[0][3] }];
set_property -dict { PACKAGE_PIN AA15 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChN[0][3] }];
set_property -dict { PACKAGE_PIN AA19 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChP[0][4] }];
set_property -dict { PACKAGE_PIN AA20 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChN[0][4] }];
set_property -dict { PACKAGE_PIN AB19 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChP[0][5] }];
set_property -dict { PACKAGE_PIN AB20 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChN[0][5] }];
set_property -dict { PACKAGE_PIN V16  IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChP[0][6] }];
set_property -dict { PACKAGE_PIN V17  IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChN[0][6] }];
set_property -dict { PACKAGE_PIN W15  IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChP[0][7] }];
set_property -dict { PACKAGE_PIN W16  IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChN[0][7] }];

# ADC lane 1: frame/data clocks and differential data pairs
set_property -dict { PACKAGE_PIN AB17 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcFClkP[1] }];
set_property -dict { PACKAGE_PIN AC17 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcFClkN[1] }];
set_property -dict { PACKAGE_PIN AC18 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcDClkP[1] }];
set_property -dict { PACKAGE_PIN AD18 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcDClkN[1] }];

set_property -dict { PACKAGE_PIN AF14 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChP[1][0] }];
set_property -dict { PACKAGE_PIN AF15 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChN[1][0] }];
set_property -dict { PACKAGE_PIN AD15 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChP[1][1] }];
set_property -dict { PACKAGE_PIN AE15 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChN[1][1] }];
set_property -dict { PACKAGE_PIN AD16 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChP[1][2] }];
set_property -dict { PACKAGE_PIN AE16 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChN[1][2] }];
set_property -dict { PACKAGE_PIN AC14 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChP[1][3] }];
set_property -dict { PACKAGE_PIN AD14 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChN[1][3] }];
set_property -dict { PACKAGE_PIN AC19 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChP[1][4] }];
set_property -dict { PACKAGE_PIN AD19 IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChN[1][4] }];
set_property -dict { PACKAGE_PIN Y17  IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChP[1][5] }];
set_property -dict { PACKAGE_PIN Y18  IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChN[1][5] }];
set_property -dict { PACKAGE_PIN W18  IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChP[1][6] }];
set_property -dict { PACKAGE_PIN W19  IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChN[1][6] }];
set_property -dict { PACKAGE_PIN V18  IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChP[1][7] }];
set_property -dict { PACKAGE_PIN V19  IOSTANDARD LVDS DIFF_TERM TRUE } [get_ports { adcChN[1][7] }];


# ADC sample clock
set_property -dict { PACKAGE_PIN V14  IOSTANDARD LVDS } [get_ports { adcClkP }];
set_property -dict { PACKAGE_PIN W14  IOSTANDARD LVDS } [get_ports { adcClkN }];

# ADC SPI and control
set_property -dict { PACKAGE_PIN AE6  IOSTANDARD LVCMOS18 } [get_ports { adcSclk }];
set_property -dict { PACKAGE_PIN AE5  IOSTANDARD LVCMOS18 } [get_ports { adcSdio }];
set_property -dict { PACKAGE_PIN AF3  IOSTANDARD LVCMOS18 } [get_ports { adcCsb }];
set_property -dict { PACKAGE_PIN AE2  IOSTANDARD LVCMOS18 } [get_ports { adcSync }];
set_property -dict { PACKAGE_PIN AF2  IOSTANDARD LVCMOS18 } [get_ports { adcPdwn }];

## Fast DACs

# SA feedback - labeled SQ1_BIAS on the FPGA sheet; crossed at the top-level harness.
set_property -dict { PACKAGE_PIN U21  IOSTANDARD LVCMOS33 } [get_ports { saFbDb[0] }];
set_property -dict { PACKAGE_PIN U22  IOSTANDARD LVCMOS33 } [get_ports { saFbDb[1] }];
set_property -dict { PACKAGE_PIN V22  IOSTANDARD LVCMOS33 } [get_ports { saFbDb[2] }];
set_property -dict { PACKAGE_PIN U24  IOSTANDARD LVCMOS33 } [get_ports { saFbDb[3] }];
set_property -dict { PACKAGE_PIN U25  IOSTANDARD LVCMOS33 } [get_ports { saFbDb[4] }];
set_property -dict { PACKAGE_PIN V23  IOSTANDARD LVCMOS33 } [get_ports { saFbDb[5] }];
set_property -dict { PACKAGE_PIN V24  IOSTANDARD LVCMOS33 } [get_ports { saFbDb[6] }];
set_property -dict { PACKAGE_PIN U26  IOSTANDARD LVCMOS33 } [get_ports { saFbDb[7] }];
set_property -dict { PACKAGE_PIN V26  IOSTANDARD LVCMOS33 } [get_ports { saFbDb[8] }];
set_property -dict { PACKAGE_PIN W25  IOSTANDARD LVCMOS33 } [get_ports { saFbDb[9] }];
set_property -dict { PACKAGE_PIN W26  IOSTANDARD LVCMOS33 } [get_ports { saFbDb[10] }];
set_property -dict { PACKAGE_PIN V21  IOSTANDARD LVCMOS33 } [get_ports { saFbDb[11] }];
set_property -dict { PACKAGE_PIN W21  IOSTANDARD LVCMOS33 } [get_ports { saFbDb[12] }];
set_property -dict { PACKAGE_PIN AA25 IOSTANDARD LVCMOS33 } [get_ports { saFbDb[13] }];

set_property -dict { PACKAGE_PIN AB25 IOSTANDARD LVCMOS33 } [get_ports { saFbWrt[0] }];
set_property -dict { PACKAGE_PIN W23  IOSTANDARD LVCMOS33 } [get_ports { saFbWrt[1] }];
set_property -dict { PACKAGE_PIN W24  IOSTANDARD LVCMOS33 } [get_ports { saFbWrt[2] }];
set_property -dict { PACKAGE_PIN AB26 IOSTANDARD LVCMOS33 } [get_ports { saFbWrt[3] }];

set_property -dict { PACKAGE_PIN AC26 IOSTANDARD LVCMOS33 } [get_ports { saFbClk[0] }];
set_property -dict { PACKAGE_PIN Y25  IOSTANDARD LVCMOS33 } [get_ports { saFbClk[1] }];
set_property -dict { PACKAGE_PIN Y26  IOSTANDARD LVCMOS33 } [get_ports { saFbClk[2] }];
set_property -dict { PACKAGE_PIN AA23 IOSTANDARD LVCMOS33 } [get_ports { saFbClk[3] }];

set_property -dict { PACKAGE_PIN AB24 IOSTANDARD LVCMOS33 } [get_ports { saFbSel[0] }];
set_property -dict { PACKAGE_PIN Y23  IOSTANDARD LVCMOS33 } [get_ports { saFbSel[1] }];
set_property -dict { PACKAGE_PIN AA24 IOSTANDARD LVCMOS33 } [get_ports { saFbSel[2] }];
set_property -dict { PACKAGE_PIN Y22  IOSTANDARD LVCMOS33 } [get_ports { saFbSel[3] }];

set_property -dict { PACKAGE_PIN AA22 IOSTANDARD LVCMOS33 } [get_ports { saFbReset[0] }];
set_property -dict { PACKAGE_PIN AC23 IOSTANDARD LVCMOS33 } [get_ports { saFbReset[1] }];
set_property -dict { PACKAGE_PIN AC24 IOSTANDARD LVCMOS33 } [get_ports { saFbReset[2] }];
set_property -dict { PACKAGE_PIN W20  IOSTANDARD LVCMOS33 } [get_ports { saFbReset[3] }];

set_property -dict { PACKAGE_PIN AE25 IOSTANDARD LVCMOS33 } [get_ports { saFbSleep }];

# SQ1 feedback
set_property -dict { PACKAGE_PIN N16  IOSTANDARD LVCMOS33 } [get_ports { sq1FbDb[0] }];
set_property -dict { PACKAGE_PIN K25  IOSTANDARD LVCMOS33 } [get_ports { sq1FbDb[1] }];
set_property -dict { PACKAGE_PIN K26  IOSTANDARD LVCMOS33 } [get_ports { sq1FbDb[2] }];
set_property -dict { PACKAGE_PIN R26  IOSTANDARD LVCMOS33 } [get_ports { sq1FbDb[3] }];
set_property -dict { PACKAGE_PIN P26  IOSTANDARD LVCMOS33 } [get_ports { sq1FbDb[4] }];
set_property -dict { PACKAGE_PIN M25  IOSTANDARD LVCMOS33 } [get_ports { sq1FbDb[5] }];
set_property -dict { PACKAGE_PIN L25  IOSTANDARD LVCMOS33 } [get_ports { sq1FbDb[6] }];
set_property -dict { PACKAGE_PIN P24  IOSTANDARD LVCMOS33 } [get_ports { sq1FbDb[7] }];
set_property -dict { PACKAGE_PIN N24  IOSTANDARD LVCMOS33 } [get_ports { sq1FbDb[8] }];
set_property -dict { PACKAGE_PIN N26  IOSTANDARD LVCMOS33 } [get_ports { sq1FbDb[9] }];
set_property -dict { PACKAGE_PIN M26  IOSTANDARD LVCMOS33 } [get_ports { sq1FbDb[10] }];
set_property -dict { PACKAGE_PIN R25  IOSTANDARD LVCMOS33 } [get_ports { sq1FbDb[11] }];
set_property -dict { PACKAGE_PIN P25  IOSTANDARD LVCMOS33 } [get_ports { sq1FbDb[12] }];
set_property -dict { PACKAGE_PIN N19  IOSTANDARD LVCMOS33 } [get_ports { sq1FbDb[13] }];

set_property -dict { PACKAGE_PIN M20  IOSTANDARD LVCMOS33 } [get_ports { sq1FbWrt[0] }];
set_property -dict { PACKAGE_PIN M24  IOSTANDARD LVCMOS33 } [get_ports { sq1FbWrt[1] }];
set_property -dict { PACKAGE_PIN L24  IOSTANDARD LVCMOS33 } [get_ports { sq1FbWrt[2] }];
set_property -dict { PACKAGE_PIN P19  IOSTANDARD LVCMOS33 } [get_ports { sq1FbWrt[3] }];

set_property -dict { PACKAGE_PIN P20  IOSTANDARD LVCMOS33 } [get_ports { sq1FbClk[0] }];
set_property -dict { PACKAGE_PIN M21  IOSTANDARD LVCMOS33 } [get_ports { sq1FbClk[1] }];
set_property -dict { PACKAGE_PIN M22  IOSTANDARD LVCMOS33 } [get_ports { sq1FbClk[2] }];
set_property -dict { PACKAGE_PIN P23  IOSTANDARD LVCMOS33 } [get_ports { sq1FbClk[3] }];

set_property -dict { PACKAGE_PIN N23  IOSTANDARD LVCMOS33 } [get_ports { sq1FbSel[0] }];
set_property -dict { PACKAGE_PIN N21  IOSTANDARD LVCMOS33 } [get_ports { sq1FbSel[1] }];
set_property -dict { PACKAGE_PIN N22  IOSTANDARD LVCMOS33 } [get_ports { sq1FbSel[2] }];
set_property -dict { PACKAGE_PIN R21  IOSTANDARD LVCMOS33 } [get_ports { sq1FbSel[3] }];

set_property -dict { PACKAGE_PIN P21  IOSTANDARD LVCMOS33 } [get_ports { sq1FbReset[0] }];
set_property -dict { PACKAGE_PIN R22  IOSTANDARD LVCMOS33 } [get_ports { sq1FbReset[1] }];
set_property -dict { PACKAGE_PIN R23  IOSTANDARD LVCMOS33 } [get_ports { sq1FbReset[2] }];
set_property -dict { PACKAGE_PIN T24  IOSTANDARD LVCMOS33 } [get_ports { sq1FbReset[3] }];

set_property -dict { PACKAGE_PIN AF22 IOSTANDARD LVCMOS33 } [get_ports { sq1FbSleep }];

# SQ1 bias - labeled SA_FB on the FPGA sheet; crossed at the top-level harness.
set_property -dict { PACKAGE_PIN E15  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasDb[0] }];
set_property -dict { PACKAGE_PIN E16  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasDb[1] }];
set_property -dict { PACKAGE_PIN G17  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasDb[2] }];
set_property -dict { PACKAGE_PIN F18  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasDb[3] }];
set_property -dict { PACKAGE_PIN F17  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasDb[4] }];
set_property -dict { PACKAGE_PIN E17  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasDb[5] }];
set_property -dict { PACKAGE_PIN E18  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasDb[6] }];
set_property -dict { PACKAGE_PIN D18  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasDb[7] }];
set_property -dict { PACKAGE_PIN H17  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasDb[8] }];
set_property -dict { PACKAGE_PIN H18  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasDb[9] }];
set_property -dict { PACKAGE_PIN D19  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasDb[10] }];
set_property -dict { PACKAGE_PIN D20  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasDb[11] }];
set_property -dict { PACKAGE_PIN G19  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasDb[12] }];
set_property -dict { PACKAGE_PIN F20  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasDb[13] }];

set_property -dict { PACKAGE_PIN F19  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasWrt[0] }];
set_property -dict { PACKAGE_PIN E20  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasWrt[1] }];
set_property -dict { PACKAGE_PIN H19  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasWrt[2] }];
set_property -dict { PACKAGE_PIN G20  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasWrt[3] }];

set_property -dict { PACKAGE_PIN K20  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasClk[0] }];
set_property -dict { PACKAGE_PIN J20  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasClk[1] }];
set_property -dict { PACKAGE_PIN J18  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasClk[2] }];
set_property -dict { PACKAGE_PIN J19  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasClk[3] }];

set_property -dict { PACKAGE_PIN L19  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasSel[0] }];
set_property -dict { PACKAGE_PIN L20  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasSel[1] }];
set_property -dict { PACKAGE_PIN K16  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasSel[2] }];
set_property -dict { PACKAGE_PIN K17  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasSel[3] }];

set_property -dict { PACKAGE_PIN M17  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasReset[0] }];
set_property -dict { PACKAGE_PIN L18  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasReset[1] }];
set_property -dict { PACKAGE_PIN L17  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasReset[2] }];
set_property -dict { PACKAGE_PIN K18  IOSTANDARD LVCMOS33 } [get_ports { sq1BiasReset[3] }];

set_property -dict { PACKAGE_PIN AE22 IOSTANDARD LVCMOS33 } [get_ports { sq1BiasSleep }];

# Auxiliary DAC bank
set_property -dict { PACKAGE_PIN J8   IOSTANDARD LVCMOS33 } [get_ports { auxDb[0] }];
set_property -dict { PACKAGE_PIN H9   IOSTANDARD LVCMOS33 } [get_ports { auxDb[1] }];
set_property -dict { PACKAGE_PIN H8   IOSTANDARD LVCMOS33 } [get_ports { auxDb[2] }];
set_property -dict { PACKAGE_PIN G10  IOSTANDARD LVCMOS33 } [get_ports { auxDb[3] }];
set_property -dict { PACKAGE_PIN G9   IOSTANDARD LVCMOS33 } [get_ports { auxDb[4] }];
set_property -dict { PACKAGE_PIN J13  IOSTANDARD LVCMOS33 } [get_ports { auxDb[5] }];
set_property -dict { PACKAGE_PIN H13  IOSTANDARD LVCMOS33 } [get_ports { auxDb[6] }];
set_property -dict { PACKAGE_PIN J11  IOSTANDARD LVCMOS33 } [get_ports { auxDb[7] }];
set_property -dict { PACKAGE_PIN J10  IOSTANDARD LVCMOS33 } [get_ports { auxDb[8] }];
set_property -dict { PACKAGE_PIN H14  IOSTANDARD LVCMOS33 } [get_ports { auxDb[9] }];
set_property -dict { PACKAGE_PIN G14  IOSTANDARD LVCMOS33 } [get_ports { auxDb[10] }];
set_property -dict { PACKAGE_PIN H12  IOSTANDARD LVCMOS33 } [get_ports { auxDb[11] }];
set_property -dict { PACKAGE_PIN H11  IOSTANDARD LVCMOS33 } [get_ports { auxDb[12] }];
set_property -dict { PACKAGE_PIN F9   IOSTANDARD LVCMOS33 } [get_ports { auxDb[13] }];

set_property -dict { PACKAGE_PIN F8   IOSTANDARD LVCMOS33 } [get_ports { auxWrt[0] }];
set_property -dict { PACKAGE_PIN D9   IOSTANDARD LVCMOS33 } [get_ports { auxWrt[1] }];
set_property -dict { PACKAGE_PIN D8   IOSTANDARD LVCMOS33 } [get_ports { auxWrt[2] }];
set_property -dict { PACKAGE_PIN A9   IOSTANDARD LVCMOS33 } [get_ports { auxWrt[3] }];

set_property -dict { PACKAGE_PIN A8   IOSTANDARD LVCMOS33 } [get_ports { auxClk[0] }];
set_property -dict { PACKAGE_PIN C9   IOSTANDARD LVCMOS33 } [get_ports { auxClk[1] }];
set_property -dict { PACKAGE_PIN B9   IOSTANDARD LVCMOS33 } [get_ports { auxClk[2] }];
set_property -dict { PACKAGE_PIN G11  IOSTANDARD LVCMOS33 } [get_ports { auxClk[3] }];

set_property -dict { PACKAGE_PIN F10  IOSTANDARD LVCMOS33 } [get_ports { auxSel[0] }];
set_property -dict { PACKAGE_PIN E10  IOSTANDARD LVCMOS33 } [get_ports { auxSel[1] }];
set_property -dict { PACKAGE_PIN D10  IOSTANDARD LVCMOS33 } [get_ports { auxSel[2] }];
set_property -dict { PACKAGE_PIN C12  IOSTANDARD LVCMOS33 } [get_ports { auxSel[3] }];

set_property -dict { PACKAGE_PIN C11  IOSTANDARD LVCMOS33 } [get_ports { auxReset[0] }];
set_property -dict { PACKAGE_PIN E11  IOSTANDARD LVCMOS33 } [get_ports { auxReset[1] }];
set_property -dict { PACKAGE_PIN D11  IOSTANDARD LVCMOS33 } [get_ports { auxReset[2] }];
set_property -dict { PACKAGE_PIN F14  IOSTANDARD LVCMOS33 } [get_ports { auxReset[3] }];

set_property -dict { PACKAGE_PIN Y20  IOSTANDARD LVCMOS33 } [get_ports { auxSleep }];

## Slow DACs
# Two physical devices share SPI, with separate SYNC, LDAC and RESET controls.
set_property -dict { PACKAGE_PIN T25  IOSTANDARD LVCMOS33 } [get_ports { feDacSclk }];
set_property -dict { PACKAGE_PIN T20  IOSTANDARD LVCMOS33 } [get_ports { feDacMosi }];
set_property -dict { PACKAGE_PIN R20  IOSTANDARD LVCMOS33 } [get_ports { feDacMiso }];

set_property -dict { PACKAGE_PIN T22  IOSTANDARD LVCMOS33 } [get_ports { feDacSyncB[0] }];
set_property -dict { PACKAGE_PIN T23  IOSTANDARD LVCMOS33 } [get_ports { feDacSyncB[1] }];

set_property -dict { PACKAGE_PIN U20  IOSTANDARD LVCMOS33 } [get_ports { feDacLdacB[0] }];
set_property -dict { PACKAGE_PIN T18  IOSTANDARD LVCMOS33 } [get_ports { feDacLdacB[1] }];

set_property -dict { PACKAGE_PIN P16  IOSTANDARD LVCMOS33 } [get_ports { feDacResetB[0] }];
set_property -dict { PACKAGE_PIN N17  IOSTANDARD LVCMOS33 } [get_ports { feDacResetB[1] }];

## Timing Source Select
set_property -dict { PACKAGE_PIN Y21  IOSTANDARD LVCMOS33 } [get_ports { xbarDataSel[0] }];
set_property -dict { PACKAGE_PIN AD23 IOSTANDARD LVCMOS33 } [get_ports { xbarDataSel[1] }];
set_property -dict { PACKAGE_PIN AD24 IOSTANDARD LVCMOS33 } [get_ports { xbarClkSel[0] }];
set_property -dict { PACKAGE_PIN AB22 IOSTANDARD LVCMOS33 } [get_ports { xbarClkSel[1] }];
set_property -dict { PACKAGE_PIN AC22 IOSTANDARD LVCMOS33 } [get_ports { xbarMgtSel[0] }];
set_property -dict { PACKAGE_PIN AB21 IOSTANDARD LVCMOS33 } [get_ports { xbarMgtSel[1] }];
set_property -dict { PACKAGE_PIN AC21 IOSTANDARD LVCMOS33 } [get_ports { xbarTimingSel[0] }];
set_property -dict { PACKAGE_PIN AD21 IOSTANDARD LVCMOS33 } [get_ports { xbarTimingSel[1] }];

## TES Delatch
# BICEP schematic names these outputs TES_SWITCH_0 through TES_SWITCH_7.
set_property -dict { PACKAGE_PIN R17  IOSTANDARD LVCMOS33 } [get_ports { tesDelatch[0] }];
set_property -dict { PACKAGE_PIN N18  IOSTANDARD LVCMOS33 } [get_ports { tesDelatch[1] }];
set_property -dict { PACKAGE_PIN M19  IOSTANDARD LVCMOS33 } [get_ports { tesDelatch[2] }];
set_property -dict { PACKAGE_PIN U17  IOSTANDARD LVCMOS33 } [get_ports { tesDelatch[3] }];
set_property -dict { PACKAGE_PIN T17  IOSTANDARD LVCMOS33 } [get_ports { tesDelatch[4] }];
set_property -dict { PACKAGE_PIN R18  IOSTANDARD LVCMOS33 } [get_ports { tesDelatch[5] }];
set_property -dict { PACKAGE_PIN P18  IOSTANDARD LVCMOS33 } [get_ports { tesDelatch[6] }];
set_property -dict { PACKAGE_PIN U16  IOSTANDARD LVCMOS33 } [get_ports { tesDelatch[7] }];

# Boot Memory Port Mapping
set_property -dict { PACKAGE_PIN C23  IOSTANDARD LVCMOS33 } [get_ports { bootCsL }];
set_property -dict { PACKAGE_PIN B24  IOSTANDARD LVCMOS33 } [get_ports { bootMosi }];
set_property -dict { PACKAGE_PIN A25  IOSTANDARD LVCMOS33 } [get_ports { bootMiso }];

# LEDs
set_property -dict { PACKAGE_PIN J21  IOSTANDARD LVCMOS33 } [get_ports { leds[0] }];
set_property -dict { PACKAGE_PIN H22  IOSTANDARD LVCMOS33 } [get_ports { leds[1] }];
set_property -dict { PACKAGE_PIN J24  IOSTANDARD LVCMOS33 } [get_ports { leds[2] }];
set_property -dict { PACKAGE_PIN J25  IOSTANDARD LVCMOS33 } [get_ports { leds[3] }];
set_property -dict { PACKAGE_PIN L22  IOSTANDARD LVCMOS33 } [get_ports { leds[4] }];
set_property -dict { PACKAGE_PIN K22  IOSTANDARD LVCMOS33 } [get_ports { leds[5] }];
set_property -dict { PACKAGE_PIN K23  IOSTANDARD LVCMOS33 } [get_ports { leds[6] }];
set_property -dict { PACKAGE_PIN J23  IOSTANDARD LVCMOS33 } [get_ports { leds[7] }];

# Local I2C and Temperature Alert
set_property -dict { PACKAGE_PIN D21  IOSTANDARD LVCMOS33 } [get_ports { locScl }];
set_property -dict { PACKAGE_PIN C22  IOSTANDARD LVCMOS33 } [get_ports { locSda }];
set_property -dict { PACKAGE_PIN D26  IOSTANDARD LVCMOS33 } [get_ports { tempAlertL }];

# Power Monitoring
set_property -dict { PACKAGE_PIN B20  IOSTANDARD LVCMOS33 } [get_ports { pwrScl }];
set_property -dict { PACKAGE_PIN A20  IOSTANDARD LVCMOS33 } [get_ports { pwrSda }];

# SFP I2C
set_property -dict { PACKAGE_PIN E22  IOSTANDARD LVCMOS33 } [get_ports { sfpScl[0] }];
set_property -dict { PACKAGE_PIN C21  IOSTANDARD LVCMOS33 } [get_ports { sfpSda[0] }];
set_property -dict { PACKAGE_PIN B21  IOSTANDARD LVCMOS33 } [get_ports { sfpScl[1] }];
set_property -dict { PACKAGE_PIN D23  IOSTANDARD LVCMOS33 } [get_ports { sfpSda[1] }];

# Analog Power Enable
set_property -dict { PACKAGE_PIN E21  IOSTANDARD LVCMOS33 } [get_ports { anaPwrEn }];

# VR Sync
set_property -dict { PACKAGE_PIN F23  IOSTANDARD LVCMOS33 } [get_ports { pwrSyncA }];
set_property -dict { PACKAGE_PIN G24  IOSTANDARD LVCMOS33 } [get_ports { pwrSyncB }];
set_property -dict { PACKAGE_PIN F24  IOSTANDARD LVCMOS33 } [get_ports { pwrSyncC }];

# Rail-Good Inputs
# Bit order matches WarmTdmConfig rail-status registers.
set_property -dict { PACKAGE_PIN D24  IOSTANDARD LVCMOS33 } [get_ports { railGood[0] }]; # P1.0VD_GOOD
set_property -dict { PACKAGE_PIN F22  IOSTANDARD LVCMOS33 } [get_ports { railGood[1] }]; # P1.8VD_GOOD
set_property -dict { PACKAGE_PIN E23  IOSTANDARD LVCMOS33 } [get_ports { railGood[2] }]; # P1.2V_MGT_GOOD
set_property -dict { PACKAGE_PIN G22  IOSTANDARD LVCMOS33 } [get_ports { railGood[3] }]; # P3.3VD_GOOD
set_property -dict { PACKAGE_PIN E25  IOSTANDARD LVCMOS33 } [get_ports { railGood[4] }]; # P3.5VA_GOOD
set_property -dict { PACKAGE_PIN D25  IOSTANDARD LVCMOS33 } [get_ports { railGood[5] }]; # P3.3VA_GOOD
set_property -dict { PACKAGE_PIN J26  IOSTANDARD LVCMOS33 } [get_ports { railGood[6] }]; # P2V_GOOD
set_property -dict { PACKAGE_PIN H26  IOSTANDARD LVCMOS33 } [get_ports { railGood[7] }]; # P1.8VA_GOOD
set_property -dict { PACKAGE_PIN H21  IOSTANDARD LVCMOS33 } [get_ports { railGood[8] }]; # P5.3VA_GOOD
set_property -dict { PACKAGE_PIN G21  IOSTANDARD LVCMOS33 } [get_ports { railGood[9] }]; # N5.3VA_GOOD
set_property -dict { PACKAGE_PIN H23  IOSTANDARD LVCMOS33 } [get_ports { railGood[10] }]; # N3.3VA_GOOD

# Amplifier Enables (active LOW power-down)
set_property -dict { PACKAGE_PIN AE21 IOSTANDARD LVCMOS33 } [get_ports { ampPdB[0] }];
set_property -dict { PACKAGE_PIN AF24 IOSTANDARD LVCMOS33 } [get_ports { ampPdB[1] }];
set_property -dict { PACKAGE_PIN AF25 IOSTANDARD LVCMOS33 } [get_ports { ampPdB[2] }];
set_property -dict { PACKAGE_PIN AD26 IOSTANDARD LVCMOS33 } [get_ports { ampPdB[3] }];
set_property -dict { PACKAGE_PIN AE26 IOSTANDARD LVCMOS33 } [get_ports { ampPdB[4] }];
set_property -dict { PACKAGE_PIN AE23 IOSTANDARD LVCMOS33 } [get_ports { ampPdB[5] }];
set_property -dict { PACKAGE_PIN AF23 IOSTANDARD LVCMOS33 } [get_ports { ampPdB[6] }];
set_property -dict { PACKAGE_PIN AD25 IOSTANDARD LVCMOS33 } [get_ports { ampPdB[7] }];

# RJ-45 LEDs
set_property -dict { PACKAGE_PIN F13  IOSTANDARD LVCMOS33 } [get_ports { conRxGreenLed }];
set_property -dict { PACKAGE_PIN G12  IOSTANDARD LVCMOS33 } [get_ports { conRxYellowLed }];
set_property -dict { PACKAGE_PIN F12  IOSTANDARD LVCMOS33 } [get_ports { conTxGreenLed }];
set_property -dict { PACKAGE_PIN D14  IOSTANDARD LVCMOS33 } [get_ports { conTxYellowLed }];

## Thermistors
# Local XADC inputs; each P/N pair is kept together.
set_property -dict { PACKAGE_PIN C16  IOSTANDARD LVCMOS33 } [get_ports { localThermistorP[0] }];
set_property -dict { PACKAGE_PIN B16  IOSTANDARD LVCMOS33 } [get_ports { localThermistorN[0] }];
set_property -dict { PACKAGE_PIN A18  IOSTANDARD LVCMOS33 } [get_ports { localThermistorP[1] }];
set_property -dict { PACKAGE_PIN A19  IOSTANDARD LVCMOS33 } [get_ports { localThermistorN[1] }];
set_property -dict { PACKAGE_PIN B17  IOSTANDARD LVCMOS33 } [get_ports { localThermistorP[2] }];
set_property -dict { PACKAGE_PIN A17  IOSTANDARD LVCMOS33 } [get_ports { localThermistorN[2] }];
set_property -dict { PACKAGE_PIN C19  IOSTANDARD LVCMOS33 } [get_ports { localThermistorP[3] }];
set_property -dict { PACKAGE_PIN B19  IOSTANDARD LVCMOS33 } [get_ports { localThermistorN[3] }];
set_property -dict { PACKAGE_PIN C17  IOSTANDARD LVCMOS33 } [get_ports { localThermistorP[4] }];
set_property -dict { PACKAGE_PIN C18  IOSTANDARD LVCMOS33 } [get_ports { localThermistorN[4] }];
set_property -dict { PACKAGE_PIN H16  IOSTANDARD LVCMOS33 } [get_ports { localThermistorP[5] }];
set_property -dict { PACKAGE_PIN G16  IOSTANDARD LVCMOS33 } [get_ports { localThermistorN[5] }];

# Front-end thermistor inputs
set_property -dict { PACKAGE_PIN G15  IOSTANDARD LVCMOS33 } [get_ports { feThermistorP[0] }];
set_property -dict { PACKAGE_PIN F15  IOSTANDARD LVCMOS33 } [get_ports { feThermistorN[0] }];
set_property -dict { PACKAGE_PIN J15  IOSTANDARD LVCMOS33 } [get_ports { feThermistorP[1] }];
set_property -dict { PACKAGE_PIN J16  IOSTANDARD LVCMOS33 } [get_ports { feThermistorN[1] }];

# LEMO Inputs and Outputs
set_property -dict { PACKAGE_PIN G25  IOSTANDARD LVCMOS33 } [get_ports { lemoIn[0] }];
set_property -dict { PACKAGE_PIN G26  IOSTANDARD LVCMOS33 } [get_ports { lemoIn[1] }];
set_property -dict { PACKAGE_PIN F25  IOSTANDARD LVCMOS33 } [get_ports { lemoOut[0] }];
set_property -dict { PACKAGE_PIN E26  IOSTANDARD LVCMOS33 } [get_ports { lemoOut[1] }];

## TES DACs
# Shared serial interface and eight chip selects.
set_property -dict { PACKAGE_PIN D13  IOSTANDARD LVCMOS33 } [get_ports { tesDacSclk }];
set_property -dict { PACKAGE_PIN E13  IOSTANDARD LVCMOS33 } [get_ports { tesDacDin }];
set_property -dict { PACKAGE_PIN A14  IOSTANDARD LVCMOS33 } [get_ports { tesDacLdacL }];

set_property -dict { PACKAGE_PIN E12  IOSTANDARD LVCMOS33 } [get_ports { tesDacCsL[0] }];
set_property -dict { PACKAGE_PIN C14  IOSTANDARD LVCMOS33 } [get_ports { tesDacCsL[1] }];
set_property -dict { PACKAGE_PIN C13  IOSTANDARD LVCMOS33 } [get_ports { tesDacCsL[2] }];
set_property -dict { PACKAGE_PIN B12  IOSTANDARD LVCMOS33 } [get_ports { tesDacCsL[3] }];
set_property -dict { PACKAGE_PIN B11  IOSTANDARD LVCMOS33 } [get_ports { tesDacCsL[4] }];
set_property -dict { PACKAGE_PIN B14  IOSTANDARD LVCMOS33 } [get_ports { tesDacCsL[5] }];
set_property -dict { PACKAGE_PIN B10  IOSTANDARD LVCMOS33 } [get_ports { tesDacCsL[6] }];
set_property -dict { PACKAGE_PIN A10  IOSTANDARD LVCMOS33 } [get_ports { tesDacCsL[7] }];

# Configuration bank (FPGA schematic p8): VCCO_0 and CFGBVS_0 use P3.3VD.
# Match Rev1's 33 MHz SPI-x1 boot rate; the 3 MHz default takes about 30 s.
set_property BITSTREAM.CONFIG.CONFIGRATE 33 [current_design]
set_property BITSTREAM.CONFIG.SPI_BUSWIDTH 1 [current_design]
set_property CFGBVS VCCO [current_design]
set_property CONFIG_VOLTAGE 3.3 [current_design]
