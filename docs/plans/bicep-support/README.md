# Bicep support handoff

Implement and qualify the Bicep carrier and row/column front ends on
`bicep-support`, branched from `channelization`. Remaining acceptance belongs to
[#111](https://github.com/slaclab/warm-tdm/issues/111); keep that issue open through
hardware acceptance and record candidate-specific results there.

## Current state

The three development targets, carrier power/reset and DAC startup policy,
monitoring, physical row/column mappings and Python board/FEB profiles are
implemented. `WarmTdmSystemSim` selects Rev1/Bicep assemblies from one YAML
configuration, generates matching HDL/software settings and checks live simulator
identity before device-tree startup. The December simulation fixes are committed
in `bbb5216f`; the shared DAC handshake and 128-row software defaults are also
committed. These implementations still require qualification on a fixed candidate.

The targets are `BicepK325ColumnInt1G` (coordinator), `BicepK325ColumnInt`
(follower) and `BicepK325Row`, using XC7K325TFFG676-2 and 7-bit/128-slot row
memories. Logical depth is separate from the 32 physical row outputs. The
initial Int/1G selection does not qualify future FP/10G or mixed-family profiles.
The targets remain excluded from production releases and are not qualified
hardware-loading candidates.

Bicep uses an explicit carrier profile in the shared applications: digital power
is maintained through reset, analog power is requested separately, and outputs
require rail-qualified initialization plus explicit arming. Native timing RX
P/N pins are preserved with PLL phase compensation. Register/data formats and
detector mapping remain shared; nominal front-end conversions require fitted-part
confirmation and calibration. Automatic carrier compatibility checks remain open.

## Maintained references

| Area | Contract or procedure |
|---|---|
| Target matrix and row depth | [Target catalog](../../../firmware/targets/README.md#bicep-development-targets) |
| Carrier, clocks, constraints, monitoring and startup | [Firmware guide](../../../firmware/FIRMWARE_GUIDE.md#bicep-carrier-support-foundation) |
| Board selection, monitoring and front-end conversions | [Software guide](../../../software/SOFTWARE_GUIDE.md#bicep-monitoring) |
| Physical row mapping | [Row mapping](../../design/row-mapping.md#board-wiring-physical-rs-to-carrier-dac) |
| Schematic provenance and fitted-population questions | [Schematic intake](../../reference/bicep-schematic-intake.md), [pin table](../../reference/bicep-fpga-pins.csv) |
| C00 A.3 Full Loading layout | [Review, offline board viewer and evidence tables](../../reference/bicep-c00-layout/README.md) |
| C00 power distribution and monitor interpretation | [Carrier voltage drops, layout maps and probe pairs](../../reference/bicep-c00-power/README.md) |
| System configuration, launch, scenarios and model limits | [WarmTdmSystemSim guide](../../../firmware/simulations/WarmTdmSystemSim/README_cosim.md) |
| Focused tests and vendor/CDC audit runners | [Regression guide](../../../tests/README.md) |

## Evidence and next step

The [migrated evidence record](https://github.com/slaclab/warm-tdm/issues/111#issuecomment-7397951031)
preserves the October routed-build results, focused tests and December vendor
simulation outcomes, with source-pinned original notes and artifact locations.
Corrected Rev1 and split Bicep basic checks passed; multiboard runs were interrupted.
Those results do not establish a complete Bicep scenario, pre-rename Rev1
equivalence or qualification of later source/submodule revisions.

Select and record the next fixed candidate, reconcile its SURF dependencies, then
complete the full basic/multiboard vendor scenarios and fresh affected-target
builds using the procedures above. System simulation uses Vivado 2025.1/VCS
X-2025.06; physical builds use Vivado 2024.1. Follow #111 for the remaining model,
constraint, population and staged bench checks rather than maintaining a second
acceptance checklist here.
