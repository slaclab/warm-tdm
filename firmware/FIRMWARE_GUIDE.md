# Firmware Deep-Dive Guide

Supplementary reference for AI agents working on warm-tdm firmware. For the project overview, see the root [`AGENTS.md`](../AGENTS.md).

## VHDL Language Standard

All project-owned Warm TDM VHDL, including board tops and simulation models/testbenches,
uses **VHDL-2008**. Specify `-fileType "VHDL 2008"` on RUCKUS `loadSource`
calls. The shared loader in `common/warm_tdm/ruckus.tcl` covers the RTL and models
for all firmware targets; simulation-target loaders apply the same setting to
their testbenches. GHDL compilation uses `--std=08` (its import loader does not
apply Vivado file properties). Dependencies and generated IP retain their own
language settings.

Generic defaults may therefore reference earlier generics, as in
`localXadcChannels(BICEP_G)`. Keep the referenced generic earlier in the list.
When using an existing Vivado project, reload its sources or update the affected
files' `FILE_TYPE` to `VHDL 2008` so the project reflects loader changes.

## Timing Protocol

The timing system distributes synchronization across all boards via a dedicated SelectIO LVDS link (not MGT). The protocol is defined in `common/warm_tdm/rtl/TimingPkg.vhd`. For the full protocol specification — control character semantics, row-boundary sequencing, `pwrSync` hold/release behavior, and the `LocalTimingType` record contract — see [`common/TimingProtocol.md`](common/TimingProtocol.md).

### Frame Structure

- Frame width: 259 bits (`TIMING_NUM_BITS_C`)
- Encoding: 8B/10B with K-character framing
- Carrier clock: 125 MHz (timingRxClk/timingTxClk)
- Serialization: bit-serial via `TimingSerializer*.vhd` / `TimingDeserializer*.vhd`

### K-Character Commands

| Constant | Value | K-Code | Meaning |
|----------|-------|--------|---------|
| `IDLE_C` | 0xBC | K28.5 | Link idle |
| `START_RUN_C` | 0x1C | K28.0 | Begin data acquisition run |
| `END_RUN_C` | 0x3C | K28.1 | End run |
| `ROW_SEQ_START_C` | 0x5C | K28.2 | Start of row sequence loop |
| `ROW_STROBE_C` | 0x7C | K28.3 | Commit pending row (row boundary) |
| `SAMPLE_START_C` | 0x9C | K28.4 | ADC sampling begins |
| `SAMPLE_END_C` | 0xDC | K28.6 | ADC sampling ends |
| `PWR_SYNC_WAIT_C` | 0xFC | K28.7 | Power synchronization pause |
| `STAGE_NEXT_ROW_C` | 0xF7 | K23.7 | Preload next logical row |
| `DAQ_READOUT_START_C` | 0xFD | K29.7 | DAQ readout trigger |
| `WAVEFORM_CAPTURE_C` | 0xFE | K30.7 | Trigger waveform capture |

### LocalTimingType Record

The decoded timing frame produces a `LocalTimingType` record with these fields:

| Field | Width | Description |
|-------|-------|-------------|
| `startRun` | 1 | Strobed at start of run |
| `endRun` | 1 | Strobed at end of run |
| `running` | 1 | High during active run |
| `runTime` | 64 | Clock counts since start of run |
| `rowStrobe` | 1 | Commit pending row on row-boundary |
| `rowSeqStart` | 1 | Start of row sequence loop |
| `daqReadoutStart` | 1 | DAQ readout trigger |
| `sample` | 1 | Currently in sample window |
| `firstSample` | 1 | First sample of window |
| `lastSample` | 1 | Last sample of window |
| `stageNextRow` | 1 | Preload next row |
| `rowSeq` | 8 | Sequence index in row-order list |
| `logicalRow` | 8 | Active logical row |
| `nextLogicalRow` | 8 | Pending row for next strobe |
| `rowTime` | 32 | Clocks since last row strobe |
| `rowSeqCount` | 64 | Full loops through all rows |
| `daqReadoutCount` | 64 | Number of DAQ readouts |
| `waveformCapture` | 1 | Trigger waveform capture flag |

Serialization uses SURF's `assignSlv`/`assignRecord` helpers for bit-packing.

## AXI-Lite Address Map

`WarmTdmCore` uses a 4-port crossbar defined via `AxiLiteCrossbarMasterConfigArray`:

| Index | Constant | Base Address | Size | Content |
|-------|----------|-------------|------|---------|
| 0 | `AXIL_COMMON_C` | 0x0000_0000 | 24-bit (16 MB) | XADC, boot PROM, power monitor, EEPROM, SFP I2C |
| 1 | `AXIL_TIMING_C` | 0x0100_0000 | 24-bit (16 MB) | TimingTx/Rx registers |
| 2 | `AXIL_COM_C` | 0xA000_0000 | 24-bit (16 MB) | PGP, Ethernet, RSSI status |
| 3 | `AXIL_APP_C` | 0xC000_0000 | 28-bit (256 MB) | Application registers (DataPath, DSP, DACs) |

The application crossbar (port 3) is further subdivided by each target's top-level entity.

### Pattern for Sub-Crossbars

```vhdl
constant NUM_AXIL_MASTERS_C : integer := 4;
constant AXIL_XBAR_CFG_C : AxiLiteCrossbarMasterConfigArray(...) := (
   INDEX_A => (baseAddr => X"...", addrBits => N, connectivity => X"FFFF"),
   ...);

U_XBAR : entity surf.AxiLiteCrossbar
   generic map (
      NUM_SLAVE_SLOTS_G  => 1,
      NUM_MASTER_SLOTS_G => NUM_AXIL_MASTERS_C,
      MASTERS_CONFIG_G   => AXIL_XBAR_CFG_C)
   port map (...);
```

## Platform Abstraction

Two FPGA families are supported. Selection is via the `FPGA_FAMILY_G` generic or by target-specific instantiation:

| Generic Value | Family | Transceiver | Files |
|---------------|--------|-------------|-------|
| `"7SERIES"` | Kintex-7 (XC7K160T) | GTX/GTP | `*7s.vhd` |
| `"ULTRASCALE_PLUS"` | Artix UltraScale+ (xcau25p) | GTY | `*Usp.vhd` |

Platform-split entities:
- `ClockDist7s` / `ClockDistUsp` — Reference clock buffering and distribution
- `TimingRxPhy7s` / `TimingRxPhyUsp` — Timing receive SelectIO deserialization
- `TimingTxPhy7s` / `TimingTxPhyUsp` — Timing transmit SelectIO serialization
- `TimingDeserializer7s` / `TimingDeserializerUsp` — Bit-to-word conversion
- `TimingSerializer7s` / `TimingSerializerUsp` — Word-to-bit conversion
- `PgpPhy7s` / `PgpPhyUsp` — PGP MGT wrapper
- `EthPhy7s` / `EthPhyUsp` — Ethernet MGT wrapper

### BICEP carrier support foundation

The `bicep-support` branch adds an opt-in `BICEP_G` to `WarmTdmCore`, propagated
through common configuration and timing. Its default is `false`; existing board
tops retain the legacy profile. Three BICEP development targets now connect
physical wrappers to the shared row/column applications; see the
[target catalog](targets/README.md#bicep-development-targets). Monitor transports, front-end mapping, the Python board tree and
DAC initialization remain tracked in the
[BICEP workstream](../docs/plans/bicep-support/README.md).

`TimingTx` delegates its physical regulator outputs to `WarmTdmPowerSync`.
BICEP supports HIGH and OSC, with HIGH initial/reset values on all three pins.
Both profiles use asynchronous assertion at the power-output registers, with
reset release synchronized by the clock manager. Legacy retains A/B LOW and C
HIGH reset levels, now applied even with a stopped clock. Reset assertion may
truncate an OSC pulse; a stopped clock without reset is not independently detected.
HIGH selects internal switching for the TPS62913 groups and spread-spectrum
switching for the LTM8003 group. Analog regulators remain behind `ANA_PWR_EN`.
This does not establish pre-configuration bootstrap or fitted enable strapping.

The October schematic's 52.3k TPS62913 S-CONF resistors and 40.2k LTM8003 RT
resistor imply a common nominal 1.0–1.2 MHz synchronization band. The fixed
125 MHz timing word clock therefore allows half-period dividers 53–62, with
57 (1.096491 MHz) as the BICEP default. See the
[derivation and revision boundary](../docs/reference/bicep-schematic-intake.md#bicep-osc-frequency-decision).
June's 2.2 MHz population is a different profile and is not supported by these
settings; fitted values still need checking before hardware loading.

The [timing registers](common/TimingProtocol.md#power-sync-outputs) reject LOW,
reserved modes and invalid divider writes with SLVERR. HIGH/OSC transitions
occur at half-period boundaries and OSC channels share a phase. Divider writes,
including counter resets, require all modes HIGH and `PwrSyncIdle=1`. The
internal sequence-boundary synchronization retains its half-period rollover
semantics, including when the physical outputs are HIGH.

BICEP resets the analog-power *request* to zero and holds all `ampPdB` outputs low.
An explicit analog request still uses the existing timing-lock enable condition.
`AnaPwrStatus` continues to report the enable state, not measured power or DAC
readiness. Enable remains latched through timing-lock loss until software clears
it or AXI reset occurs. A rail-qualified initialization/reinitialization state
machine, settling/timeout handling and amplifier release remain unfinished.
No current BICEP image is qualified for hardware loading.

The configuration window at core offset `0x7000` adds these read-only registers.
Writes return DECERR. Existing register addresses and `BoardId` retain their
meanings; carrier identity is a compiled profile, not a physical-board probe.

| Relative offset | Field | Meaning |
| --- | --- | --- |
| `0x30` | CarrierType `[7:0]` | 0 legacy profile, 1 BICEP profile |
| `0x34` | CarrierCapabilities `[31:0]` | Bit 0: rail-good inputs; bit 1: guarded HIGH/OSC regulator SYNC; remaining bits reserved zero |
| `0x38` | RailGood `[10:0]` | Independently synchronized raw inputs; zero for legacy profile |

RailGood bits 0 through 10 correspond to 1.0VD, 1.8VD, 1.2MGT, 3.3VD, 3.5VA,
3.3VA, 2.0VA, 1.8VA, 5.3VA, -5.3VA and -3.3VA. Independent synchronization is
appropriate for status levels; it is not an atomic snapshot or a readiness
qualification. The board top must provide the physical signals in this order.

`WarmTdmConfig(bicep=True)` exposes those new registers in Python; the default
constructor omits them so existing firmware's `ReadAll` does not touch unsupported
addresses. `TimingTx(bicep=True)` exposes HIGH/OSC modes, divider limits and
`PwrSyncIdle`, and omits the legacy `AnaPowerOn/Off` commands. These are low-level opt-ins; the complete
BICEP board tree, startup compatibility check and temperature/current-monitor
profile are not yet implemented.

XADC routing now uses `WarmTdmXadcWiring`, with the same mapping generics that
select the sequencer channels. Defaults preserve the former hardcoded legacy
pad wiring, using explicit physical-index associations in `WarmTdmPkg`:

| Physical port index | Legacy VAUX | BICEP VAUX |
| --- | --- | --- |
| local 0, 1, 2, 3, 4, 5 | 9, 10, 1, 11, 0, 3 | 0, 8, 1, 9, 2, 10 |
| front-end 0, 1 | 2, 8 | 3, 11 |

Unused VAUX inputs are tied low. Duplicate/out-of-range assignments fail an RTL
assertion. Core generics can explicitly override the defaults. This implements
pin routing only; thermistor excitation and engineering-unit calibration still
require confirmed component values.

## Constraint Organization

Active targets select shared board sources and explicit pinouts. See the
[targets README](targets/README.md) for naming, source ownership, and release
build guidance.

| File | Location | Content |
|------|----------|---------|
| `WarmTdmCore.xdc` | `common/warm_tdm/xdc/` | Cross-domain false paths, async clock groups |
| `WarmTdmCore_1g.xdc` | `common/warm_tdm/xdc/` | 1G Ethernet clock groups |
| `WarmTdmCore_10g.xdc` | `common/warm_tdm/xdc/` | 10G Ethernet clock groups |
| `ColumnFpgaBoard.xdc`, `ColumnFpgaBoardAwaXe.xdc`, `RowFpgaBoard.xdc` | `common/warm_tdm/xdc/` | Board pin assignments and I/O standards |

Each active target's `ruckus.tcl` explicitly loads its board pinout and
`WarmTdmCore.xdc`. Coordinator targets additionally load `WarmTdmCore_1g.xdc`
or `WarmTdmCore_10g.xdc`, matching `ETH_10G_G`; non-coordinators load neither.
Keep common XDC directory auto-loading disabled so a build does not combine
incompatible pinouts or Ethernet constraints.

## Simulation

Current simulation targets in `firmware/simulations/`:

| Testbench | Scope | Description |
|-----------|-------|-------------|
| `GroupTb` | Group level | Board group with device models |
| `AdcDspFpTb` | Controller | Floating-point controller acceptance bench |
| `WaferModelTb` | Detector models | Focused wafer, profile, scaling and compatibility benches |

### Running Simulation

```bash
cd firmware/simulations/GroupTb && make vcs
```

Device models in `common/warm_tdm/sim/` provide behavioral representations of external ICs (AD5679R, AD9767) and board assemblies (ColumnFpgaBoardModel, RowFpgaBoardModel, SQUID models).

The simulation environment supports PyRogue co-simulation via TCP socket bridges (`SIMULATION_G => true`, `SIM_PGP_PORT_NUM_G`).

The [sensor-wafer model README](common/warm_tdm/sim/README.md) documents detector
topology, warm/cold interfaces, device equations, synthetic-profile limits, and
focused GHDL test entry points.

## IP Cores

| Core | Path | Function |
|------|------|----------|
| Int2Fp | `common/warm_tdm/ip/Int2Fp/` | Integer to floating-point conversion |
| FpMac | `common/warm_tdm/ip/FpMac/` | Floating-point multiply-accumulate |

These are used in `AdcDsp` for PID arithmetic. The FIR filter IP (`FirFilter`) exists but is currently disabled in `ruckus.tcl`.

## Common Generics

| Generic | Type | Default | Purpose |
|---------|------|---------|---------|
| `TPD_G` | time | 1 ns | Simulation propagation delay |
| `SIMULATION_G` | boolean | false | Enable simulation-only paths |
| `RING_ADDR_0_G` | boolean | false | This board is the ring coordinator |
| `ETH_10G_G` | boolean | false | Use 10G Ethernet (vs 1G) |
| `FPGA_FAMILY_G` | string | "7SERIES" | Target FPGA family |
| `GEN_ADC_FILTER_G` | boolean | false | Generate hardware ADC filter |
| `DHCP_G` | boolean | false | Use DHCP for IP assignment |
| `IP_ADDR_G` | slv(31:0) | 192.168.3.11 | Static IP address (little-endian) |
| `ROW_ADDR_BITS_G` | integer | 5 | Number of row address bits |

### BICEP timing RX clock polarity

On the `bicep-support` branch, the BICEP tops default
`TIMING_RX_CLK_INVERT_G=true`. The shared row/column applications, `WarmTdmCore`
and `Timing` forward this independent wiring option to `TimingRx.CLK_INVERT_G`;
their defaults remain false for existing carriers. The external clock N net
lands on native P pin AA4 and the external P net on native N pin AB4. Keep the
`IBUFGDS` ports on those native P/N pins, as documented beside the XDC assignments.

`TimingRx` sets both `CLKOUT0_PHASE_G` and `CLKOUT1_PHASE_G` to 180 degrees
when compensation is enabled. These are the dedicated PLL output phase controls
specified by [AMD UG472, Table 3-8, page 87](https://docs.amd.com/api/khub/documents/1kFbRqzm2fhwGy~cLQG2yA/content).
The reversed 125 MHz input shifts the reference by 4 ns. Inverting both the
125 MHz word output and its 5x 625 MHz bit output restores their rising-edge
grids. This relies on the current odd 5x ratio; revalidate if that ratio changes.
The existing ISERDES bitslip/eye alignment establishes the serial word boundary.

The Kintex-7 `IBUFGDS` has no inversion generic. `IBUFGDS_DIFF_OUT` provides an
`OB` output, but Vivado 2024.1 rejects its dedicated route on AA4/AB4 both directly
to the PLL (`Place 30-172`) and through an input BUFG. Vendor simulation alone
passes this alternative and therefore does not establish physical feasibility.
Keep the normal input-buffer output and native P/N connections. Do not suppress
clock placement errors with `CLOCK_DEDICATED_ROUTE=FALSE` to enable this path.

After loss of the input clock, the validated recovery sequence asserts and then
clears the existing `TimingRx.ResetPll` command once the clock is available.
Automatic recovery without that command is not established.

The vendor-model regression and its invocation are described in
[tests/README.md](../tests/README.md#timing-rx-vendor-model-regression).

### BICEP constraint coverage

The BICEP clock constraints separate the independent 250 MHz, 156.25 MHz and
external timing-RX reference families. Column targets also separate the two ADC
DCO families. AXI and PGP clocks come from the same MMCM; timing-TX and 1G
Ethernet clocks also derive from reference 0. Keep those related clocks timed,
including their DNA/ICAP descendants. Do not put a derived clock in a separate
asynchronous group alongside its own parent family.

The October FPGA schematic, p8 (`FPGA_CONFIG`), connects both `VCCO_0` and
`CFGBVS_0` to `P3.3VD`. Both BICEP pinouts therefore set `CFGBVS=VCCO` and
`CONFIG_VOLTAGE=3.3`. The column top exposes SFP serial ports only in coordinator
builds, using generic-dependent vector widths; the follower width is zero.
Each target's `vivado/messages.tcl` restores error severity for `UCIO-1`,
`NSTD-1` and `CFGBVS-1` after ruckus's defaults, including before bitstream
generation. Shared SFP constraints use direct `set_property` commands that
accept either scalar or one-element vector port names. Keep ordinary Tcl
control flow out of `.xdc` files: Vivado's XDC reader supports a limited
command set ([UG903, Appendix A](https://download.amd.com/docnav/documents/UG903_2023.1_English.pdf)).
A `tclsh` check alone does not validate XDC interpretation.
Setting only the project-creation hook is insufficient: ruckus
reapplies run properties when opening a project for a batch build.

Positive internal timing slack does not establish external-interface timing.
The following audit distinguishes missing interface budgets from signals that
have no synchronous relationship to an external sampling clock. No artificial
zero-delay constraints or blanket I/O false paths are added to hide these gaps.

| Interface | Clock relationship and remaining qualification |
| --- | --- |
| AD9681 serial data and frame inputs | Source-synchronous to the two 500 MHz DCOs. DCO clocks/jitter are constrained; input min/max delays still need device timing and carrier/FEB skew budgets. IDELAY alignment tests complement, but do not replace, this budget. |
| Timing serial RX/TX | Source-synchronous 125 MHz word / 625 MHz bit clocks. Polarity is vendor-model tested; cable/receiver/transmitter skew and the adaptive input-delay range still need a documented interface budget. |
| Parallel fast-DAC data, write/select and forwarded clocks | Source-synchronous outputs. Add generated output-clock relationships and device setup/hold plus board-skew budgets after confirming the FEB mapping. These paths must not be blanket false-pathed. |
| ADC sample clock output | A forwarded sampling clock, requiring jitter/skew and ADC acceptance checks rather than an arbitrary output data delay. |
| Slow-DAC, TES-DAC, ADC configuration and PROM serial buses | Internally divided serial clocks with peripheral timing requirements. Audit clock/data/select timing and readback paths against the actual device configuration; slow operation alone is not a timing exception. |
| Rail-good inputs | Asynchronous status, captured by `U_RailGoodSync`. Any future input timing exception must stop at the first synchronizer stage. |
| I2C buses | Asynchronous sampled/filtered serial inputs and open-drain outputs; review the controller input filtering and SCL/SDA timing separately from system-clock I/O setup/hold. |
| Thermal alert | Asynchronous input currently read directly by `WarmTdmConfig`; add synchronization when completing monitoring support. Do not treat an unconstrained input as a verified CDC. |
| LEDs, static inhibits, amplifier enables and unused LEMO | No external synchronous capture relationship. Sequencing/pulse behavior and electrical state remain functional requirements; LEMO inputs are currently unused. |
| Regulator SYNC | Periodic control output with specified frequency and pulse behavior, covered by the power-sync tests; no external synchronous data capture relationship. |

The 1G `REQP-52` warning is inherited from the pinned SURF `GigEthGtx7`: its
`gtrefclk` and `gtrefclk_bufg` ports both receive `sysClk125`, which Warm TDM
produces through an MMCM/BUFG. The shipped PHY checkpoint uses GTGREFCLK.
BICEP's dedicated reference inputs are 250 MHz and 156.25 MHz, so connecting
either directly to this 125 MHz PHY would require a corresponding PHY/CPLL
configuration change. The present audit retains that PHY and its warning;
Ethernet link/jitter acceptance remains outstanding. A pin-map or clock-group
change cannot turn that fabric reference into a dedicated GTX reference path.

The routed column CDC audit also shows that the broad asynchronous groups
between `axilClk` and `timingRxWordClk` override two XPM Gray-counter
`set_max_delay -datapath_only 8` constraints. Those groups need a path-level
review so required CDC transfer bounds survive alongside intentional timing
exceptions. `report_cdc` additionally flags unsafe/unknown crossings among
`timingRxWordClk`, `adcWordClk` and `axilClk`; inspect their individual
synchronizer, handshake and reset structures before waiver or correction.
Passing setup/hold timing and physical-pin DRC does not resolve these CDC checks.
