# BICEP integer-PID 10G coordinator

Build with Vivado 2024.1 from this directory using `make prom`.
This opt-in development target uses `BicepColumnBoard` on XC7K325TFFG676-2,
with 128 logical row slots, integer PID, 10G Ethernet and coordinator timing.
It retains the BICEP 1G target's disabled ADC filter/PID debug and RSSI window
address size of 2. The Ethernet reference is the 156.25 MHz GT reference.

This profile requires the reworked C00 digital XOR gates and PWR_SYNC_A
pulldown: `PWR_SYNC_INIT_G=3'b110` sets A LOW and B/C HIGH (C/B/A bit order).
A future board target can select `3'b111` if its circuitry requires all HIGH;
firmware reports that mask to Python through `TimingTx.PwrSyncInit`. See the
[confirmed rework record](../../../docs/reference/bicep-fpga-loading.md).

The target loads the shared BICEP carrier, ADC, column and SFP pin constraints.
`xdc/BicepCore_10g.xdc` adapts the existing Rev1 10G clock constraints to the
`U_Application` wrapper hierarchy. PROM output uses the existing BICEP SPI-x1,
256-Mbit recipe; `.bit` and `.mcs.gz` images are written under `images/`.

The target is not included in aggregate or release builds. Build completion
does not establish external interface timing or hardware qualification;
remaining BICEP acceptance is tracked in
[#111](https://github.com/slaclab/warm-tdm/issues/111).
