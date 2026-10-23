# BICEP board support

## Goal and current state

Implement BICEP carrier support shared by new row and column firmware targets,
with the low-level Python support needed to configure and verify them. Work is
on `bicep-support`, branched from `channelization`. The shared carrier foundation
is implemented locally: opt-in reset/power policy, synchronized rail status and
carrier identity, effective XADC routing, and low-level Python register profiles.
The implemented interfaces and limits are in the
[firmware guide](../../../firmware/FIRMWARE_GUIDE.md#bicep-carrier-support-foundation).
Existing board tops retain the default legacy profile. The three development
targets and their two physical wrappers/pinouts now exist; the
[target catalog](../../../firmware/targets/README.md#bicep-development-targets)
describes the initial role/part/depth choices and static inhibits. They remain
outside the release build list. No complete BICEP device tree, Vivado image or
hardware acceptance is complete. No owning issue has been created.

The first increment establishes the shared controls before adding pin-facing
tops. `WarmTdmPowerSync` supports HIGH/OSC with HIGH initial/reset values and
boundary-aligned transitions. Both profiles assert output reset asynchronously;
legacy retains A/B LOW and C HIGH reset levels. `TimingTx` rejects LOW/reserved modes and allows
divider writes only at idle, within 53–62 (default 57). This follows the October
schematic's common 1.0–1.2 MHz synchronization band; the
[derivation](../../reference/bicep-schematic-intake.md#bicep-osc-frequency-decision)
also records the June population difference. The analog request
resets off and amplifier enables remain low. This does not yet implement rail-
qualified DAC startup, timeout/recovery or amplifier release. Raw rail status is
not initialization readiness. Analog enable retains the existing sticky behavior
through timing-lock loss until explicitly cleared or reset.

Focused GHDL/cocotb coverage checks both profiles' reset/configuration, all power
mode combinations, stopped power clocks, individual rail inputs and independent
thermistor P/N routing, with invalid-map rejection. GHDL analysis checks changed
integration architectures and existing row/column tops against real child entity
declarations. Python tests check the opt-in register trees and legacy command
availability. A separate actual-`TimingTx` register/waveform regression checks
AXI rejection, divider endpoints, uninterrupted low pulses, shared phase and
sequence progress. Clock/CDC/RAM/PHY fixtures limit that test's scope.
These are not vendor simulation, full source elaboration, synthesis,
clock-routing or bench evidence; see the
[regression entry point](../../../tests/warm_tdm/board_support/test_board_support.py).

**Next:** implement and validate timing RX clock polarity compensation, then
rail-qualified DAC initialization and reinitialization. Physical wrappers use
native AA4/AB4 P/N pins, exposing the reversed board clock to the receiver until
compensation is added. Complete the row permutation and column channel/reference
profile before releasing the fast-DAC sleep and slow-DAC reset inhibits.
All seven phase exits remain open: target syntax, interface and pin coverage
checks do not establish full vendor elaboration, placement or electrical behavior.

Evidence: [schematic analysis](../../reference/bicep-schematic-intake.md),
[target conventions](../../../firmware/targets/README.md),
[firmware guide](../../../firmware/FIRMWARE_GUIDE.md),
[timing protocol](../../../firmware/common/TimingProtocol.md), and
[regression guide](../../../tests/README.md).

The October carrier export identifies a 325T FPGA and TMP451, but loses some
instance values/population. The June export corroborates distinct divider values,
LTC4151 addresses and analog-enable loading while showing older components and
control wiring. A current variant-correct export remains needed; do not combine
June population with October connectivity into an assumed assembled board.
The timing RX clock inversion is user-confirmed and requires RTL compensation.
Detailed uncertainties remain in findings BCP-01 through BCP-10 of the analysis.

## Proposed implementation choices

- Keep target directories as thin Makefile/Tcl/build-hook configurations. Put
  BICEP pin-facing row/column tops and pinouts under `common/warm_tdm/rtl` and
  `common/warm_tdm/xdc`. Reuse the current board integration through small,
  explicit generics/ports; factor shared application logic only where needed
  to avoid copying an entire board top. No target loads RTL from a sibling.
- Share carrier behavior through `WarmTdmCore`, `WarmTdmCommon`, `WarmTdmConfig`
  and timing modules, with existing-board defaults retained. Keep carrier
  identity, front-end wiring/conversions and detector logical RowMap separate.
- Reuse PGP/Ethernet, timing character/frame formats, eight-channel acquisition,
  integer/FP DSP and fast-DAC engines. Preserve existing register addresses and
  data formats. Allocate new registers/windows after checking the crossbars;
  document intentional BICEP device-tree differences.
- Identify BICEP and its capabilities explicitly in read-only registers/build
  metadata. Do not repurpose `BoardId`, which is the PGP ring address. Python
  selects the matching board profile and checks compatibility before startup
  writes. Existing software selection remains valid for existing targets.
- Implemented development target set: `ColumnBicepBoard325Int1G` (coordinator),
  `ColumnBicepBoard325Int` (follower), and `RowBicepBoard325` (follower).
  Use `XC7K325TFFG676-2`, 250/156.25 MHz references and `prom` packaging,
  following the October export. No existing targets are renamed. Preserve `USE_FLOAT_PID_G` so FP siblings can
  be added without another implementation; qualify FP/10G variants when selected.
- Proposed first row capacity is `ROW_ADDR_BITS_G=7` for both applications,
  with PID debug and optional ADC filtering disabled for initial bring-up.
  Seven bits accommodate the documented 120-slot example, but do not select
  detector geometry or expand the 32 physical row outputs. Confirm resource
  fit and keep all memory sizes and Python row counts consistent.

The initial integer/1G selection is a bring-up proposal, not an inferred BICEP
requirement. Confirm PID, coordinator placement, Ethernet speed and row capacity
before fixing the release matrix. Those choices do not block shared support work.

## Implementation sequence

### 1. Establish the board interface and target configurations

Produce a complete checked signal-to-pin table from the current design, covering
bank voltage/I/O standard, clock pair polarity, DAC bank/channel routing,
crossbar selects, sleep/reset/enable controls, 11 rail-good inputs, XADC, ADC,
slow-DAC/TES buses, SFP and boot flash. Trace the inherited SA-feedback/SQ1-bias
harness-name crossing through to functional ports. Mark unresolved population
separately from known pin connectivity. Match netlist evidence to its revision.

The initial targets, physical wrappers and pinouts are implemented using the
current 325T configurations as templates. Their [pin table](../../reference/bicep-fpga-pins.csv)
covers all exposed ports, including the functional SA-feedback/SQ1-bias harness
crossing and ADC lane/channel transpose. GHDL analyzes the new wrappers against
real child entity declarations; Tcl loader and pin-coverage checks pass. The
add-target build linter reports zero errors for the new targets (its three
shared-source warnings assume a directory named `shared`; this repository uses
`common/warm_tdm`). Full vendor elaboration and pin/clock DRC remain outstanding.

Both column targets select `ColumnBicepBoard` and its common pinout; their Tcl
sets the role and Ethernet generics. The coordinator additionally loads the
1G timing constraints and existing `WarmTdmCoreSfp.xdc`, whose four SFP0 pins
match BICEP. For subsequent target changes, explicitly load one applicable
board pinout and the appropriate common/Ethernet constraints. Use the existing 256-Mbit SPI image recipe as a starting point and
check it against the fitted flash. Apply warm-tdm license headers to new sources
and hooks. Keep the aggregate Makefile and target catalog aligned; add production
release membership only when the selected images are ready for qualification.

**Exit:** source elaboration succeeds; every physical top port has an intentional
assignment/tie-off; pin and bank checks pass. Scaffold images are not bring-up
candidates until steps 2 and 3 pass.

### 2. Implement power/reset behavior and board status

Add a BICEP-specific power policy through `TimingTx` and `WarmTdmConfig`:

- Maintain digital regulator enable through configuration handoff, reset and
  absence/loss of the timing link. Define the static free-running SYNC state
  from the fitted circuit; remove the legacy A-channel HIGH-to-LOW rule only
  for BICEP. Cover initial port values and registered reset values, not just
  software-written configuration.
- Initially keep analog outputs inactive. Make analog enable, amplifier power
  down and DAC sleep/reset sequencing explicit. Existing `WarmTdmConfig`
  requests analog power at reset and enables it after timing lock; BICEP needs
  a deliberate alternative. Define allowed power-sync modes/frequency changes
  so ordinary control writes cannot inadvertently remove digital power.
- Synchronize physical rail-good inputs into each consuming domain. Report
  requested enable, measured rail status and initialization readiness separately;
  retain the existing meaning of `AnaPwrStatus` for compatibility.
- Gate DAC initialization on rail readiness plus device settling, and re-arm
  after analog power cycles. The current row driver uses a fixed two-second,
  one-shot wait; a power cycle must not leave DACs uninitialized. Define a
  bounded timeout/fault indication. Hardware bootstrap before configuration
  and thermal shutdown remain hardware responsibilities.
- Retain the timing protocol's sequence-boundary `pwrSync` wait/release semantics.
  The implemented October profile uses dividers 53–62, default 57; verify fitted
  S-CONF/RT values before loading it. June and October differ.

**Exit:** focused simulation covers cold/warm reset, delayed/missing rail-good,
analog off/on, missing timing clock, timing-lock loss/recovery and control writes.
Digital power remains enabled, outputs remain inactive until initialized, and
legacy power behavior passes with the deliberate change to asynchronous output
reset assertion. Resolve BCP-01/02 population
questions before hardware loading.

### 3. Compensate timing RX polarity and validate clocks

Propagate a compile-time RX-polarity option through the BICEP top, `WarmTdmCore`,
`Timing` and `TimingRx`, defaulting to existing behavior. Map the input buffer
onto native differential P/N pins, and select a supported dedicated-clock
polarity/phase implementation that restores the intended sampling relationship.
Avoid a fabric clock inverter or an unverified port-name swap. Document the
external net-to-native-pin and internal clock conventions together.

Check the 250 MHz reference, 156.25 MHz secondary reference (6.4 ns constraint),
125 MHz timing/AXI domains and ADC clock constraints. Audit hierarchy-dependent
XDC after adding wrappers; no stale patterns silently matching zero objects.

**Exit:** a vendor-primitive simulation exercises the physically inverted pair,
lock, decoding, row/sample alignment and reset/relock, alongside the legacy
polarity. Vivado clock/pin DRC and timing analysis pass. A behavioral bypass alone
does not validate clock compensation.

### 4. Add monitoring transport and minimal Python support

Extend `WarmTdmCommon` for the two PAC1954 devices and the confirmed temperature
monitor, preserving existing windows. First prove the selected SURF I2C transport
can express PAC command-only REFRESH and variable-width transfers; add a small
transaction adapter if required. Keep one arbitrated owner of the physical
power bus and bounded completion/error reporting for absent devices.

XADC physical wiring and sequencer channel selection now share the explicit
index-to-channel mappings through the core. Mirror those mappings in
`_BoardTemp.py` and the BICEP board device constructors; calibration remains pending.

Add PyRogue identity/status controls, TMP451/PAC1954 access, refresh/read ordering
and raw measurements. Keep shunt resistance and thermistor excitation as explicit
profile parameters awaiting confirmed values; raw telemetry can be verified
before engineering-unit calibration. Establish actual LTC4151 address-to-rail
association. EEPROM provisioning is outside the initial bring-up requirement.

**Exit:** modeled I2C transactions check addressing, widths, byte order, refresh,
NACK/error completion and device selection. Python smoke checks exercise the
new tree and retain the legacy tree. Validate XADC channel order independently
of the production mapping constants.

### 5. Integrate the BICEP row front end

Make `RowDacDriver`'s fixed physical permutation selectable, preserving its
legacy default. Trace all 32 outputs before using the candidate grouped/reversed
mapping. Apply it consistently to manual writes, FasOn/FasOff, zeroing and timed
RowMap operation; detector mapping remains a separate layer.

**Exit:** an independently derived connector/DAC scoreboard checks all 32
physical outputs, output-off transitions and power-cycle initialization. Exercise
logical rows above 63 and the highest supported slot for the selected depth.
No output is duplicated or omitted by the physical permutation.

### 6. Integrate the BICEP column front end

Reuse `DataPath`, AD9681 configuration/alignment and fast-DAC engines. Adapt the
slow-DAC engine from three chip selects to the two physical BICEP devices, with
explicit address/channel mapping and deliberate LDAC/reset behavior. Represent
SA bias and offset on their shared device and slow SQ1 bias on the other. Fit
selection determines fast/slow SQ1 routing; do not invent a software mux.

Retain the eight-channel AD5542 interface and add the BICEP TES relay/output
mapping. Pair these RTL changes with the necessary low-level board/front-end
Python profile so bring-up does not issue legacy DAC writes or apply legacy TES
sign/conversion assumptions. Resolve AD5679 part/reference/startup behavior
before enabling analog outputs; software cannot correct pre-configuration
reference contention. Calibrated analog models await current FEB population.

**Exit:** verify ADC lane/channel ordering with test patterns, all slow-DAC
selects/channels, all eight TES selects, relay polarity and fast-DAC output banks.
Run representative DSP-to-DAC/readout checks for the selected PID path. No DSP
algorithm or frame-format changes are required by this port.

### 7. Qualify images and perform staged bench acceptance

Use focused GHDL/cocotb tests for digital behavior, vendor simulation for clocking
and device primitives, and a BICEP-aware GroupTb configuration for coordinator,
column follower and row follower operation. Keep models of the physical inversion
and connector permutation outside the DUT. Exercise register access, timing,
readout and ring recovery; include legacy regression coverage for modified shared
modules. Follow the regression guide's separate simulation toolchain.

Build the selected BICEP images with **Vivado 2024.1**, then representative legacy
row, column and AwaXe configurations affected by shared changes. Elaborate all
affected targets and require full build evidence for each image selected for
release. Record source/submodule revisions, setup/hold timing, CDC findings,
utilization, unconstrained-path/port checks and image checksums. Do not suppress
new clock/pin violations to obtain a bitfile.

Bench order: digital rails/reset and register access; monitoring and timing lock;
controlled analog enable and zero-output initialization; all 32 row outputs;
all eight ADC/feedback/TES channels; multi-board acquisition; flash programming
and cold boot after RAM-loaded operation succeeds. Verify power cycles and
recovery as well as steady-state behavior. Check current/temperature scaling
against fitted parts and measurements before using calibrated controls.

**Exit:** selected images and matching software satisfy recorded bench acceptance.
Update permanent interface/target/timing documentation with implemented behavior.
When work tracking is created, keep unfinished acceptance on the owning issue
and revision-specific results on issue/PR records; this plan is not evidence
that any acceptance check has passed.
