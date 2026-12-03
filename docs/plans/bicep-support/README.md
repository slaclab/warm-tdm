# BICEP board support

## Goal and current state

Implement BICEP carrier support shared by new row and column firmware targets,
with the low-level Python support needed to configure and verify them. Work is
on `bicep-support`, branched from `channelization`. The shared carrier foundation
is implemented locally: opt-in reset/power policy, synchronized rail status and
carrier identity, effective XADC routing, and low-level Python register profiles.
The implemented interfaces and limits are in the
[firmware guide](../../../firmware/FIRMWARE_GUIDE.md#bicep-carrier-support-foundation).
Existing board tops retain the default Rev1 profile. The three development
targets and their two physical wrappers/pinouts now exist; the
[target catalog](../../../firmware/targets/README.md#bicep-development-targets)
describes the initial role/part/depth choices and default output inhibits. They remain
outside the release build list. Development images have been built; row and
column Python profiles are now implemented. Automatic carrier compatibility
checks, current-source builds and hardware acceptance remain incomplete.
No owning issue has been created.

The shared controls are connected through the physical wrappers. `WarmTdmPowerSync` supports HIGH/OSC with HIGH initial/reset values and
boundary-aligned transitions. Both profiles assert output reset asynchronously;
legacy retains A/B LOW and C HIGH reset levels. `TimingTx` rejects LOW/reserved modes and allows
divider writes only at idle, within 53–62 (default 57). This follows the October
schematic's common 1.0–1.2 MHz synchronization band; the
[derivation](../../reference/bicep-schematic-intake.md#bicep-osc-frequency-decision)
also records the June population difference. The analog request resets off.
Rail-qualified DAC initialization, timeouts, explicit output enable and repeatable
startup are now implemented locally. Analog enable retains its sticky meaning;
DAC readiness and output enable are separate. The
[startup contract](../../../firmware/FIRMWARE_GUIDE.md#bicep-dac-startup) describes
registers, handshake, settling and recovery. The column profile follows the
user-selected schematic population: two AD5679R-2 devices with external 2.5 V
references. It disables their internal references and initializes all slow/TES
outputs to zero; parallel DACs initialize to midscale independently of RAM.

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

**Next:** restore remote Vivado access and rebuild all three BICEP targets with
Vivado 2024.1. Both rdsrv419 and rdsrv401 SSH attempts timed out during this
increment, so none of the new startup or CDC changes has vendor build evidence.
Inspect detailed CDC/reset/RAM paths and Gray-transfer bounds with
[`audit_bicep_cdc.tcl`](../../../tests/warm_tdm/board_support/audit_bicep_cdc.tcl).
Clock groups do not establish CDC safety; review crossings structurally and fix
missing synchronization in RTL with SURF blocks.
The row permutation is now implemented and locally tested (phase 5 below).
The column mapping and nominal conversion profile are also implemented locally
(phase 6 below). The row Python tree and nominal conversion model are also
implemented. Complete physical qualification before hardware loading. Physical timing inversion
still uses the accepted native pins and 180-degree PLL outputs.

The constraints now use XDC asynchronous clock groups for independent clock
families and SURF-protected domain interfaces, retaining timed serializer
bit/word relationships. The implementation-only endpoint-discovery script has
been removed. DAC startup controls/status and raw carrier inputs already use
SURF synchronizers. `TimingTx` frequency monitors now enable the SURF FIFO
crossing from the AXI reference domain into the word-clock register bank.
The SURF VHDL conventions now state the XDC clock-group policy explicitly.
The previously reported XPM Gray max-delay overrides remain an open physical
qualification item; inspect effective constraints and bus-skew requirements in
the new Vivado build. The local constraint tests do not establish netlist CDC.
No board/cable skew budgets are available. The
[device-limit derivation](../../../firmware/FIRMWARE_GUIDE.md#bicep-external-timing-budget-inputs)
records ADC/DAC limits and the missing signed board terms; no arbitrary zero-skew
I/O constraints were added. The inherited 1G fabric GTX reference remains open.

Local board-support/register checks pass (30, including the frequency CDC
regression with real SURF FIFOs and distinct clocks). The common-clock bypass
fails that different-frequency stress case but passes with ideal aligned 125 MHz
clocks. Earlier BICEP reports marked AXI/TX paths safely timed; the new FIFO
setting follows the asynchronous constraint policy, not a demonstrated failure
of the previous hardware. Pin-sequence scoreboards
verify all 32 row and 32 column fast-DAC startup writes, both slow-DAC reference
commands and 32 slow outputs, and eight TES writes followed by LDAC. Tests cover
reinitialization, an in-flight host SPI transfer, stopped timing clocks, stale
idle/completion acknowledgements, prerequisite loss, timeouts and explicit output
arming. The parallel DAC fixture supplies nonzero RAM values and substitutes AXI
CDC transport; the serial test uses the real SURF SPI engine/inferred shadow RAM.
These checks do not establish analog behavior or implemented CDC/timing.

The earlier row/follower full builds and corrected coordinator implementation
results in phase 3 describe the **previous inhibited revision**, not the present
source. Their manifests/reports/images remain in ignored
`build-evidence/bicep-qual-20261023/`. SFP pin assignments, strict physical-I/O
checks and the native timing input/PLL solution remain unchanged. Automatic DAC
programming is now active after an analog-power request; output release still
requires a separate post-readiness software enable. These targets remain outside
the release list and are not qualified hardware-loading candidates.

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
The timing RX clock inversion is user-confirmed; RTL compensation is implemented
and covered by the vendor-model regression described in phase 3.
Detailed uncertainties remain in findings BCP-01 through BCP-10 of the analysis.

## Board naming

The original carrier is now named **Rev1**, alongside **Bicep**. Python common
and timing devices use `boardType='Rev1'/'Bicep'`; RTL uses the `WarmTdmBoardType`
enum (`REV1_C`/`BICEP_C`) through `BOARD_TYPE_G`. Rev2 is intentionally unsupported
until its own hardware profile exists, even if it resembles Bicep.

Rev1 target directories, release entries and pinouts carry the Rev1 name.
Target names order carrier, FPGA, daughter board and firmware options, for example
`Rev1K325ColumnInt1G` and `BicepK325Row`. `K160`/`K325` identify Kintex-7 parts
and separate the carrier revision from the FPGA size without punctuation.
A `1G`/`10G` suffix identifies a coordinator; followers omit
the suffix and instantiate no hardware Ethernet. The separate `Coord` marker
and literal `Board` are omitted from target names. Column targets explicitly
identify `Int`/`Fp`, including the older 160T and AwaXe configurations.
`ColumnBoard` and `RowBoard` are the shared RTL applications; their instance
hierarchy is unchanged. Python devices, board wrappers and pinouts use family-first
names with a `Board` suffix. Legacy Python compatibility classes and CLI board
aliases have been removed. HardwareGroup device paths remain unchanged.
Python board selection is checked by the CLI; the concrete board constructors
pass fixed profiles. Shared device constructors trust that selection, so direct
callers must supply a supported `boardType`. There is no repeated validation
helper or additional device base class.
See the [software migration notes](../../../software/SOFTWARE_GUIDE.md#carrier-names).

Naming validation: 54 local RTL/target-loader/register/helper tests and 17
subtests passed, plus 11 actual-Rogue monitoring/profile/compatibility tests and
the CLI selection test. Rev1 and Bicep reset, power, startup and thermistor
behavior retain regression coverage. No Vivado build or hardware acceptance
was performed for this rename.
The subsequent target-name reorder passed all 27 target-loader/pinout/catalog
checks, including FPGA part, Ethernet suffix and PID selection consistency. Historical
build results below use current target names; archived artifacts retain the
names used when those images were built.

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
- Implemented development target set: `BicepK325ColumnInt1G` (coordinator),
  `BicepK325ColumnInt` (follower), and `BicepK325Row` (follower).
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
`common/warm_tdm`). Vendor elaboration and initial routing pass; remaining clock/CDC qualification
is recorded below.

Both column targets select `BicepColumnBoard` and its common pinout; their Tcl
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

The compile-time `TIMING_RX_CLK_INVERT_G` option is now implemented through
both BICEP tops, the shared applications, `WarmTdmCore`, `Timing` and `TimingRx`.
The BICEP defaults select 180-degree phase on both PLL outputs; legacy defaults
remain unchanged. Native P/N input-buffer connections are retained. The
[firmware guide](../../../firmware/FIRMWARE_GUIDE.md#bicep-timing-rx-clock-polarity)
records the clock conventions and UG472 phase-control reference.

Vivado 2024.1 vendor-model simulation passes initial lock, word-clock phase,
row/sample decoding, PLL reset/relock and clock-loss recovery through the existing
software `ResetPll` command. Both polarities decode 120 row boundaries and 117
sample windows over three runs. Automatic recovery without `ResetPll` is not
established. Disabling compensation in the negative control triggers the expected
phase assertion. The reusable runner is documented in
[tests/README.md](../../../tests/README.md#timing-rx-vendor-model-regression).

A direct `IBUFGDS_DIFF_OUT.OB` replacement passes simulation but fails Vivado
2024.1 dedicated clock placement on AA4/AB4, both directly into the PLL and
through an input BUFG. Retain the PLL solution; no clock-route override was added.
Probe inputs/logs are in ignored `build-evidence/bicep-buffer-20261023/`.

The constraint follow-up uses Vivado 2024.1 and commit `5d536f6` plus the
recorded working-tree patch. Row and follower targets completed full `make prom`
builds (exit 0), generating `.bit` and `.mcs.gz` images. Strict physical-I/O
checks on copied routed checkpoints pass; deliberately clearing `anaPwrEn`'s
I/O standard is rejected by `NSTD-1`. The coordinator runs required a correction
to the shared SFP XDC: direct constraints replace an unsupported Tcl loop, and
one wildcard query resolves either scalar or vector ports without duplicates.
Corrected implementation runs start from copied, fully linked `opt_design`
checkpoints, retaining the synthesized RTL and all other constraints. Both
coordinators complete placement/routing and `.bit`/`.mcs` generation (exit 0).
The BICEP coordinator also passes the strict guard and negative control. The final wildcard XDC spelling is
also checked directly with `read_xdc` on the linked legacy checkpoint; the
legacy rerun used an equivalent scalar query with the same four assignments.

| Target | Routed WNS / WHS (ns) | Missing input / output delays | Result |
| --- | --- | --- | --- |
| `BicepK325Row` | +0.171 / +0.049 | 22 / 151 | Full build and strict guard pass |
| `BicepK325ColumnInt` | +0.139 / +0.052 | 41 / 162 | Full build and strict guard pass |
| `BicepK325ColumnInt1G` | +0.025 / +0.050 | 41 / 165 | Corrected implementation, images and guard pass |
| `Rev1K325ColumnInt1G` | +0.223 / +0.049 | 30 / 167 | Corrected implementation and images pass |

Completed BICEP results have zero setup/hold total negative slack and no
unclocked or unconstrained internal endpoints. Configuration-voltage and
unused-follower-SFP violations are resolved; related AXI/PGP/timing-TX paths
are timed and pass. Remaining external timing budgets, CDC/max-delay exceptions,
RAM/reset and serializer warnings, and the inherited Ethernet GTGREFCLK warning
are not waived by those results. The
[constraint audit](../../../firmware/FIRMWARE_GUIDE.md#bicep-constraint-coverage)
records their scope. Full hardware qualification remains open. The legacy regression retains its
pre-existing unused auxiliary/amplifier/reset/second-PGP port assignment warnings;
its four SFP pins are now verified and `AVAL-326` is absent. This regression
checks shared-SFP compatibility and internal timing, not full legacy pin closure.

Evidence is retained in ignored `build-evidence/bicep-qual-20261023/`, including
source manifests, patches, reports, images, guard tests and CDC audits. Remote
roots are `/u1/bareese/agent-builds/warm-tdm/`:
`bicep-qual-20261023-1632-{coord,row}` on rdsrv419 and
`bicep-qual-20261023-1632-{column,legacy}` on rdsrv401. Corrected coordinator
runs use the `sfp-corrected/` subdirectories; initial coordinator images with
missing SFP assignments are superseded. Earlier PLL-route evidence remains in
`build-evidence/bicep-{row-,column-,}20261023/` and Git history.

Check the 250 MHz reference, 156.25 MHz secondary reference (6.4 ns constraint),
125 MHz timing/AXI domains and ADC clock constraints. Audit hierarchy-dependent
XDC after adding wrappers; no stale patterns silently matching zero objects.

**Exit:** a vendor-primitive simulation exercises the physically inverted pair,
lock, decoding, row/sample alignment and reset/relock, alongside the legacy
polarity. Vivado clock/pin DRC and timing analysis pass. A behavioral bypass alone
does not validate clock compensation.

### 4. Add monitoring transport and minimal Python support

Implemented locally: the existing SURF I2C AXI bridge accepts optional per-device
register tables; one master handles both LTC4151s and both PAC1954s. PAC transport
supports 1–4 byte payloads and command-only REFRESH/REFRESH_V. Seven-byte
accumulators and general-call refresh are explicitly rejected. The Python
common/core BICEP profile adds PAC1954 and TMP451 drivers, explicit snapshot
commands, calibrated shunt parameters and BICEP thermistor channel ordering.
The [firmware contract](../../../firmware/FIRMWARE_GUIDE.md#bicep-power-and-temperature-monitoring)
and [software contract](../../../software/SOFTWARE_GUIDE.md#bicep-monitoring)
describe the supported readout and limits. SURF support is committed as
`4cd6479a0` on `i2c-register-tables` and submitted in
[SURF PR #1553](https://github.com/slaclab/surf/pull/1553). This revision is based
on `pre-release` at `c50df1c9d`; it does not include the unmerged RSSI RX work
from the former `49c1168c6` pin. That work remains on SURF's
`fix/rssi-rx-keepalive-integration` branch and needs reconciliation before a
BICEP image relying on those RX fixes is qualified.

XADC physical wiring and sequencer channel selection now share the explicit
index-to-channel mappings through the core. Mirror those mappings in
`_BoardTemp.py` and the BICEP board device constructors; calibration remains pending.

Shunt resistance and thermistor excitation remain explicit profile parameters
awaiting confirmed values; raw telemetry can be verified before engineering-unit
calibration. Establish actual LTC4151 address-to-rail association. EEPROM
provisioning is outside the initial bring-up requirement.

**Exit:** modeled I2C transactions check addressing, widths, byte order, refresh,
NACK/error completion and device selection. Python smoke checks exercise the
new tree and retain the legacy tree. Validate XADC channel order independently
of the production mapping constants.

Local monitoring validation passes: 30 existing carrier/startup and register
profile cases, one real-wire AXI/I2C regression, eight actual-Rogue sensor-driver
cases, and five actual-Rogue common/core/calibration cases (44 distinct pytest
cases). The wire test also covers response backpressure, simultaneous read/write
requests, short-after-long zero extension, clock timeout and mid-transfer reset.
The Python tree check uses independently specified channel order and a zeroed
memory peer; it does not emulate XADC or sensor physics. Ruckus import and GHDL
integration analysis pass. All edited/new SURF HDL passes VSG; `WarmTdmCommon`
has the same nine pre-existing lint findings as HEAD (primitive spelling and
lowercase exponents). No Vivado build or hardware measurement has validated
this monitoring increment. Calibration/population confirmation remains open.

### 5. Integrate the BICEP row front end

**Implemented locally (2026-12-02):** `RowDacDriver.ROW_DAC_MAP_G` defaults to
the unchanged Rev1 permutation. `RowBoard` selects the Bicep grouped/reversed
table through `BOARD_TYPE_G`. The carrier and row schematic trace now confirms
all 32 outputs, including AD9767 select polarity and the mating connector pins;
see the [mapping contract](../../design/row-mapping.md#board-wiring-physical-rs-to-carrier-dac).
ManualSet, manual FasOn/FasOff writes, ManualRowOn/Off and timed RowMap operations
share the translation. Initialization already covers every carrier channel.
Detector RowMap and register/Python interfaces remain unchanged.

**Local validation:** two focused GHDL/cocotb cases pass, one for each profile.
An independent bank/channel pin decoder
checks all 32 outputs, real AXI/CDC/RowMap/Fas memories, output-off transitions,
logical slots 96..127 (the highest slot at the selected 7-bit depth), disabled
and foreign-board entries, output inhibition and reinitialization. The existing
board support, DAC startup and Bicep target suites also pass (21 cases).

`BicepRowBoard` and `BicepRowFeb` now expose the Bicep core/monitoring profile,
existing row registers and all 32 physical RS conversion models. CLI selection
pairs `--rowBoardType Bicep` with `--rowFrontEnd BicepRowFeb`. The nominal model
uses the 1.25 V carrier reference and includes the row FEB's 49.9 kohm output
bleeders. Rogue tests check construction without startup writes, all physical
manual/Fas addresses, logical slot 127, explicit zeroing, conversion equations
and unchanged Rev1 scaling. See the [software contract](../../../software/SOFTWARE_GUIDE.md#bicep-row-front-end).

**Remaining acceptance:** fresh Vivado 2024.1 build/timing checks and physical
connector measurements, including power cycling. Simulation initialization is
not evidence of analog settling or board power behavior.

### 6. Integrate the BICEP column front end

**Implemented locally (2026-12-02):** the existing two-chip `FeSpi`/startup RTL
is paired with `BicepColumnBoard` and `BicepColumnFeb` Python profiles. SYNC0
channels 0..7/8..15 map slow SQ1 P/N; SYNC1 channels 0..7/8..15 map SA bias/offset.
The expanded DAC sheets, connector assignments and all eight column hierarchy
instances preserve those indices. Fast feedback and ADC paths need no additional
column permutation. Detector mapping and DSP/frame formats remain unchanged.

The TES driver uses the eight positive AD5542 outputs, active-high high-current
relays and a separate Bicep circuit model. It honors staged writes, waits for
serial completion before LDAC, and propagates transaction failures. The nominal
model keeps both output filters in circuit and bounds commands by DAC range and
an adjustable ideal compliance ceiling. It describes the drawn direct onboard
path, not the optional inversion/external routing variants.

The user selected schematic-note fast-DAC series resistances (SAFB 3.48k,
SQ1FB 1k, SQ1Bias 4.99k per leg). Carrier DAC reference/termination and SA receive
gain are set from the trace. Slow SQ1 voltage access is available, but the
profile describes fast SQ1 bias population and does not invent a runtime mux.
See [column software use and limits](../../../software/SOFTWARE_GUIDE.md#bicep-column-front-end).

**Local validation:** real Rogue tests check both integer/FP column trees,
all slow/TES channel addresses, current/voltage conversions, offset polarity,
staging and failed-write behavior, and unchanged Rev1 conversion defaults.
CLI tests check paired Bicep selections. The GHDL/cocotb DAC regression now
decodes host writes to all 32 slow-DAC channels as well as startup and all eight
TES selects. Existing target pin/load tests pass.

**Remaining acceptance:** ADC patterns and alignment on hardware, measured
polarity/gain/compliance and relay behavior, all fast-DAC banks, and representative
DSP-to-DAC/readout operation. Fresh Vivado 2024.1/vendor and bench qualification
remain open. Nominal circuit models do not establish fitted population or
calibrated current accuracy; pre-configuration AD5679 reference contention remains
a hardware acceptance concern despite the implemented reference-disable command.

### 7. Qualify images and perform staged bench acceptance

The [system simulation implementation plan](SIMULATION_PLAN.md) specifies the
`WarmTdmSystemSim` rename, board/model hierarchy, shared YAML configuration,
generated HDL/software manifest, runtime scenarios and staged implementation.

**Top-level Bicep co-simulation is implemented locally, pending vendor qualification.**
`WarmTdmSystemSim` replaces `GroupTb` and selects explicit Rev1/Bicep assemblies
from YAML. Bicep models cover the production wrappers, external timing crossing,
rail/startup controls, connector mappings, slow/TES DACs and PAC1954/TMP451
transactions. Generated HDL and the host manifest share a build digest checked
through an independent simulator endpoint before DUT startup. Runtime scenarios
exercise faults, connector observations, ADC alignment, readout and masks.
Focused GHDL model/interface tests and manifest-selected real Rogue tree start/stop
with memory emulation pass; these do not establish full-system behavior. Both
remote build hosts timed out, so Rev1 equivalence, Bicep basic/multiboard VCS
runs, selected detector-response qualification and fresh physical builds remain
open. See the [operating instructions](../../../firmware/simulations/WarmTdmSystemSim/README_cosim.md).

Use focused GHDL/cocotb tests for digital behavior, vendor simulation for clocking
and device primitives, and `WarmTdmSystemSim` for coordinator,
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
