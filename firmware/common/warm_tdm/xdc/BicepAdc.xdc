# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.

# ADC receive clocks. Pin mapping transposes schematic [channel][lane] to RTL [lane][channel].
create_clock -name adcDClk0 -period 2.000 [get_ports {adcDClkP[0]}]
create_clock -name adcDClk1 -period 2.000 [get_ports {adcDClkP[1]}]
set_input_jitter adcDClk0 0.35
set_input_jitter adcDClk1 0.35
# Each ADC DCO is independent of the carrier references and timing RX.
set_clock_groups -asynchronous \
    -group [get_clocks -include_generated_clocks gtRefClk0] \
    -group [get_clocks -include_generated_clocks gtRefClk1] \
    -group [get_clocks -include_generated_clocks timingRxClk] \
    -group [get_clocks -include_generated_clocks adcDClk0] \
    -group [get_clocks -include_generated_clocks adcDClk1]
