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
`localXadcChannels(BOARD_TYPE_G)`. Keep the referenced generic earlier in the list.
When using an existing Vivado project, reload its sources or update the affected
files' `FILE_TYPE` to `VHDL 2008` so the project reflects loader changes.

Follow [SURF's VHDL conventions](submodules/surf/docs/vhdl-conventions.md) for
project RTL, simulation models, wrappers and testbenches, including its
two-process pattern, registered interfaces, clock-domain grouping and port-map
annotations. Check edited files
with `vsg -c firmware/submodules/surf/vsg-linter.yml -f <files>` from the repository
root; the written conventions also apply where lint rules are disabled.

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

`WarmTdmCore` selects the carrier with `BOARD_TYPE_G : WarmTdmBoardType`,
propagated through common configuration and timing. `REV1_C` (the default) and
`BICEP_C` are defined in `WarmTdmPkg`; role, FPGA size and front end remain
separate selections. Rev2 has no supported profile yet. Three BICEP development targets now connect
physical wrappers to the shared row/column applications; see the
[target catalog](targets/README.md#bicep-development-targets). Front-end mapping
and Python board/FEB profiles are implemented; see the
[software guide](../software/SOFTWARE_GUIDE.md#bicep-monitoring). Remaining
simulation, build and hardware acceptance belongs to
[#111](https://github.com/slaclab/warm-tdm/issues/111), with a concise
[workstream handoff](../docs/plans/bicep-support/README.md).

The BICEP row/column pinout constraints set `BITSTREAM.CONFIG.CONFIGRATE=33`
and `BITSTREAM.CONFIG.SPI_BUSWIDTH=1`, matching Rev1's nominal 33 MHz SPI-x1
flash boot. The default 3 MHz rate takes approximately 30 seconds to transfer
an uncompressed XC7K325T image; 33 MHz reduces nominal transfer time to about
2.8 seconds, excluding startup overhead and oscillator tolerance. Regenerate
both the bitstream and MCS after changing these settings; repackaging an old
bitstream does not change its configuration clock. Verify cold boot on hardware.

Keep SPI x1 for current bring-up. A future bench experiment can evaluate SPI x4:
the October BICEP schematic (PDF page 8) connects all four U4 flash data pins
to FPGA D00-D03. Set `BITSTREAM.CONFIG.SPI_BUSWIDTH=4` in both BICEP pinout
constraints and `spix4` in all BICEP `vivado/promgen.tcl` files, retaining
`CONFIGRATE=33`. Regenerate the bitstream and MCS, then check repeated cold boots
and measure configuration time before adopting x4. Quad-SPI boot is not yet
validated on BICEP.

`TimingTx` delegates its physical regulator outputs to `WarmTdmPowerSync`.
`PWR_SYNC_INIT_G : slv(2 downto 0)` selects static/reset pin levels in **C/B/A**
order. It propagates from `BicepColumnBoard` / `BicepRowBoard` through the shared
board/core/timing hierarchy to the output registers. Current BICEP targets
explicitly select `PWR_SYNC_INIT_G=3'b110`: A LOW, B/C HIGH. Digital U30A/B/C XOR
gates require A LOW to keep supplies enabled with ENABLE high; see the
[confirmed rework record](../docs/reference/bicep-fpga-loading.md#confirmed-loading-and-startup-mechanism).
A future revision that restores the original static polarity can select
`3'b111` in its target once its circuit is confirmed, without changing shared
RTL. This does not establish that revision's hardware qualification.

The generic also selects mode-register reset values, the accepted BICEP static
mode for each group, and the static levels required for `PwrSyncIdle`. Each
BICEP group accepts its configured static level or OSC; the opposite static
level and reserved modes are rejected. It does not invert OSC phase. Legacy
Rev1 retains its fixed `"100"` reset profile and existing mode behavior; overriding
that profile is rejected during elaboration/simulation.

Both profiles use asynchronous assertion at the power-output registers, with
reset release synchronized by the clock manager. Legacy retains A/B LOW and C
HIGH reset levels, now applied even with a stopped clock. Reset assertion may
truncate an OSC pulse; a stopped clock without reset is not independently detected.
For the current reworked profile, the static levels select free-running digital
supplies, internal switching for the analog TPS62913 group and spread-spectrum
switching for the LTM8003 group. Analog regulators remain behind `ANA_PWR_EN`.
This does not establish pre-configuration bootstrap or fitted enable strapping.

The October schematic's 52.3k TPS62913 S-CONF resistors and 40.2k LTM8003 RT
resistor imply a common nominal 1.0–1.2 MHz synchronization band. The fixed
125 MHz timing word clock therefore allows half-period dividers 53–62, with
57 (1.096491 MHz) as the BICEP default. See the
[derivation and revision boundary](../docs/reference/bicep-schematic-intake.md#bicep-osc-frequency-decision).
June's 2.2 MHz population is a different profile and is not supported by these
settings; fitted values still need checking before hardware loading.

The [timing registers](common/TimingProtocol.md#power-sync-outputs) reject modes
that conflict with the compiled static levels, reserved modes and invalid divider
writes with SLVERR. Static/OSC transitions occur at half-period boundaries and
OSC channels share a phase. Divider writes, including counter resets, require
all configured static modes and `PwrSyncIdle=1`. The
internal sequence-boundary synchronization retains its half-period rollover
semantics, including when the physical outputs are static.

BICEP resets the analog-power *request* (`AnaPwrEn`) to one, matching Rev1.
The analog enable stays low during reset and asserts once timing-clock lock is
present, without a software power request. BICEP initially holds all `ampPdB`
outputs low; DAC output enable still requires an explicit write after readiness.
`AnaPwrStatus` continues to report the enable state, not measured power or DAC
readiness. Enable remains latched through timing-lock loss until software clears
it or AXI reset occurs. DAC initialization and output release now use the
[separate startup handshake](#bicep-dac-startup) below.
No current BICEP image is qualified for hardware loading.

The configuration window at core offset `0x7000` adds the identity/status
registers below. Writes to read-only fields return DECERR. Existing register addresses and `BoardId` retain their
meanings; carrier identity is a compiled profile, not a physical-board probe.

| Relative offset | Field | Meaning |
| --- | --- | --- |
| `0x30` | CarrierType `[7:0]` | 0 legacy profile, 1 BICEP profile |
| `0x34` | CarrierCapabilities `[31:0]` | Bit 0: rail-good inputs; bit 1: guarded static/OSC regulator SYNC; bit 2: DAC startup; remaining bits reserved zero |
| `0x38` | RailGood `[10:0]` | Independently synchronized raw inputs; zero for legacy profile |

RailGood bits 0 through 10 correspond to 1.0VD, 1.8VD, 1.2MGT, 3.3VD, 3.5VA,
3.3VA, 2.0VA, 1.8VA, 5.3VA, -5.3VA and -3.3VA. Independent synchronization is
appropriate for status levels; it is not an atomic snapshot or a readiness
qualification. The board top must provide the physical signals in this order.

`WarmTdmConfig(boardType='Bicep')` exposes those new registers in Python; the default
constructor omits them so existing firmware's `ReadAll` does not touch unsupported
addresses. `TimingTx(boardType='Bicep')` exposes each group's
static/OSC modes, divider limits and `PwrSyncIdle`, and omits the legacy
`AnaPowerOn/Off` commands. These are low-level opt-ins; the complete
BICEP board tree and startup compatibility check remain incomplete. The common
monitoring profile is available through `WarmTdmCommon(boardType='Bicep')` and
`WarmTdmCore(boardType='Bicep')`.

Both board families expose `TimingTx.PwrSyncInit` at status word `0x88`, bits
10:8. Software reads this compiled mask directly; it has no independent default
mask or older-image fallback. Bit 0 remains the divider-reconfiguration status
(`PwrSyncIdle`); all other bits are reserved zero. BICEP requires its static
modes and levels before divider writes, while Rev1 always allows them.
`PwrSyncStaticLevels` supplies the operating levels used by the group control:
the compiled mask for BICEP, the existing all-LOW unsynchronized policy for Rev1
(which differs from Rev1's `"100"` reset mask). Raw mode enums expose physical
LOW/HIGH/OSC choices; RTL continues to reject the opposite static level on BICEP.
The group control commits all three modes together and uses each board's own
profile. Software and firmware must be updated together for this register contract.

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

### BICEP power and temperature monitoring

`WarmTdmCommon` retains one SURF I2C master on the power bus. Its optional
per-register table selects the actual transaction width and permissions. All
device registers use AXI offset `4 * register_pointer` within these windows:

| Core offset | Device | 7-bit I2C address | Transport |
| --- | --- | --- | --- |
| `0x3000` | LTC4151 (BICEP U19A analog, Rev1 digital) | `0x6f` | One byte |
| `0x3400` | LTC4151 (BICEP U19B digital, Rev1 analog) | `0x6a` | One byte |
| `0x3800` | PAC1954 U26 (BICEP) | `0x10` | Table-selected 1–4 bytes |
| `0x3c00` | PAC1954 U28 (BICEP) | `0x11` | Table-selected 1–4 bytes |
| `0x100000` | TMP451 (BICEP), SA56004 (legacy) | `0x4c` | One byte, separate local bus |

PAC1954 values are big-endian on the wire and right justified in the AXI word;
unused high bytes are zero. Writes require all meaningful low-byte strobes.
REFRESH (`0x00`) and REFRESH_V (`0x1f`) write only the command byte; AXI payload
is ignored. Seven-byte accumulator registers (`0x03`–`0x06`), general-call
REFRESH_G and reserved registers return DECERR without a bus transaction.
RO writes and command reads also fail. NACK and timeout return SLVERR; failed
reads carry the existing SURF I2C error code. BYTE_COUNT and I2C_HISPEED must
remain disabled. The existing fixed-width device profile remains the default.

See the [software readout contract](../software/SOFTWARE_GUIDE.md#bicep-monitoring)
and [SURF transport description](submodules/surf/protocols/i2c/README.md).
Wire-level simulation and Rogue memory tests cover this implementation; a new
Vivado 2024.1 build and physical monitoring/calibration checks remain outstanding.

## Constraint Organization

Active targets select shared board sources and explicit pinouts. See the
[targets README](targets/README.md) for naming, source ownership, and release
build guidance.

| File | Location | Content |
|------|----------|---------|
| `WarmTdmCore.xdc` | `common/warm_tdm/xdc/` | Cross-domain false paths, async clock groups |
| `WarmTdmCore_1g.xdc` | `common/warm_tdm/xdc/` | 1G Ethernet clock groups |
| `WarmTdmCore_10g.xdc` | `common/warm_tdm/xdc/` | 10G Ethernet clock groups |
| `Rev1ColumnBoard.xdc`, `Rev1ColumnAwaXeBoard.xdc`, `Rev1RowBoard.xdc` | `common/warm_tdm/xdc/` | Board pin assignments and I/O standards |

Each active target's `ruckus.tcl` explicitly loads its board pinout and
`WarmTdmCore.xdc`. Coordinator targets additionally load `WarmTdmCore_1g.xdc`
or `WarmTdmCore_10g.xdc`, matching `ETH_10G_G`; non-coordinators load neither.
Keep common XDC directory auto-loading disabled so a build does not combine
incompatible pinouts or Ethernet constraints.

## Simulation

Current simulation targets in `firmware/simulations/`:

| Testbench | Scope | Description |
|-----------|-------|-------------|
| `WarmTdmSystemSim` | Group level | Board group with device models |
| `AdcDspFpTb` | Controller | Floating-point controller acceptance bench |
| `WaferModelTb` | Detector models | Focused wafer, profile, scaling and compatibility benches |

### Running Simulation

```bash
cd firmware/simulations/WarmTdmSystemSim
make vcs SIM_CONFIG=configs/bicep-basic.yaml
```

Choose a checked-in Rev1/Bicep YAML preset or a validated custom configuration.
The generated HDL package and `sim-manifest.json` supply board families, firmware
options, load topology and bridge ports. Launch software with `--simManifest`;
its live simulator identity check runs before DUT initialization. See the
[system simulation guide](simulations/WarmTdmSystemSim/README_cosim.md) for build,
elaboration, toolchain and scenario commands.

Device models in `common/warm_tdm/sim/` include AD5679R, AD9767, AD5542,
PAC1954 and TMP451 models, explicit `Rev1*BoardSim`/`Bicep*BoardSim` assemblies,
separate front ends and shared SQUID models.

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
| `ROW_ADDR_BITS_G` | integer | 7 at board tops | Logical row-address bits; target Tcl can override this (see the [target row-depth table](targets/README.md#row-depth-and-software-settings)) |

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

BICEP uses `set_clock_groups -asynchronous` in `BicepCore.xdc`,
`BicepAdc.xdc` and `BicepCore_1g.xdc`. The independent reference/DCO families
are separated, as are the AXI, PGP, timing-TX, DNA/ICAP and Ethernet/AXI
interfaces that use SURF CDC blocks. Serializer bit/word clocks and related
Ethernet clocks stay together so their internal relationships remain timed.
The first-stage rail-good and thermal-input exceptions also live in XDC.
There is no implementation-time Tcl endpoint-discovery script.

Follow the [SURF clock-group conventions](submodules/surf/docs/vhdl-conventions.md#clock-groups-and-implementation-constraints).
The DAC startup request/enable levels cross through `SynchronizerVector` into
timing-RX; idle/done levels cross back before AXI-domain aggregation. They are
independent status/control levels with a return-to-zero initialization handshake,
not a coherently sampled binary word. Rail-good and thermal status use SURF
synchronizers. `TimingTx` frequency monitors use `SyncClockFreq` with
`COMMON_CLK_G=false` to match the asynchronous grouping of their AXI reference
and word-clock result domains. Both clocks derive from the same 125 MHz fabric
reference through separate MMCM/PLL paths. Earlier BICEP reports classified the
paths as safely timed when left timed; the FIFO change avoids relying on that
relationship under the current clock groups, rather than demonstrating a failure
of the previous hardware. Source-synchronous I/O still needs its own timing budget.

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
| Rail-good inputs | Asynchronous status, captured by `U_BoardStartup/U_RailSync`. The input timing exception stops at stage zero of each rail synchronizer. |
| I2C buses | Asynchronous sampled/filtered serial inputs and open-drain outputs; review the controller input filtering and SCL/SDA timing separately from system-clock I/O setup/hold. |
| Thermal alert | Captured by `U_TempAlertSync` for both profiles. The BICEP physical-input exception ends at the first synchronizer D pin. |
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

The earlier routed column audit showed two XPM Gray-counter
`set_max_delay -datapath_only 8` constraints overridden by clock groups.
Restoring the standard clock-group policy does not resolve that physical-bound
qualification item: SURF wrappers can instantiate XPM internally. Inspect each
instance's effective constraints and physical requirements in the new build;
do not waive an ignored bound or infer safe CDC from positive setup/hold slack.
See [AMD's exception-precedence guidance](https://docs.amd.com/r/2024.1-English/ug1387-acap-hardware-ip-platform-dev-methodology/Clock-Exceptions-Precedence-Over-set_max_delay).

Fresh Vivado 2024.1 `report_cdc -details`, clock-interaction, ignored-exception,
bus-skew and methodology reports remain required for all three targets. Review
reset/handshake/RAM structures and repair any raw crossings in RTL using SURF
blocks. Clock groups remove inter-domain timing analysis; they do not establish
CDC correctness. Earlier routed results do **not** qualify this revision.

### BICEP qualification procedure

Use a fixed firmware/software candidate and record the source/submodule
revisions, target generics, fitted board revision and image hashes. Build physical
targets with Vivado 2024.1. Preserve setup/hold, utilization, pin/bank DRC,
unconstrained-path/port and CDC reports with the candidate; run the
[CDC audit](../tests/README.md#deterministic-rtl-checks) against its implemented design.
Review the interface budgets above independently of internal timing slack.
Use the [system simulation guide](simulations/WarmTdmSystemSim/README_cosim.md)
for the separate vendor simulation toolchain and modeled checks.

Before loading hardware, reconcile the
[schematic findings](../docs/reference/bicep-schematic-intake.md) with the fitted
carrier/FEB population, regulator ECO state, reference configuration and flash
geometry. Then proceed in stages: digital rails/reset and register access;
monitoring and timing lock; controlled analog enable and initialization; explicit
output arming and connector measurements; multi-board acquisition and recovery.
Exercise power cycles as well as steady-state behavior. Calibrate telemetry and
front-end conversions against independent measurements. Test flash programming
and cold boot only after RAM-loaded operation succeeds.

Record candidate-specific results and outstanding acceptance on
[#111](https://github.com/slaclab/warm-tdm/issues/111). Earlier development images
and nominal circuit models do not establish acceptance of the fitted hardware.

### DAC startup architecture

On `bicep-support`, startup policy lives outside the register bank and DAC
engines. `WarmTdmCommon` instantiates two siblings:

```text
WarmTdmConfig -- software requests --> WarmTdmBoardStartup
              <-- status / clear ---
                                      |
                              config.dacInit / dacEnable
                                      |
                     +----------------+----------------+
                     |                                 |
             Board timing controls                   FeSpi
              (timing clock)                       (AXI clock)
                     |                                 |
              FastDacDriver /                   SerialDacDriver
              RowDacDriver
```

`WarmTdmStartupRequestType` carries analog-power and DAC-enable requests.
`WarmTdmStartupStatusType` carries actual power, synchronized rails, readiness,
qualified enable, initialization request, state, faults and a hardware-clear
signal for the enable-request register. `WarmTdmConfig` retains the existing
register addresses, reset values and hardware-clear semantics; it has no rail
qualification timer, power sequencer or DAC startup FSM. It also assembles the
existing configuration bus from register values and controller status.

`WarmTdmBoardStartup` synchronizes raw rails and timing lock, implements sticky
analog enable, and selects the startup policy via `RAIL_QUALIFIED_G`. The BICEP
integration selects this policy and uses `WarmTdmDacStartup` for qualification,
timeouts, settling and recovery. Legacy integration retains automatic analog
power after lock and continuously enabled outputs.

The board tops connect startup controls directly to SURF primitives. BICEP
row and column boards use `SynchronizerVector` to cross the qualified request
and enable into the timing clock domain. Legacy boards use one `PwrUpRst`
instance for the two-second initialization delay after timing reset, with normal
outputs continuously enabled. AwaXe uses the same legacy delay. Simulation
shortens it through `SIM_SPEEDUP_G`. The named `dacInitRequest` and
`dacOutputEnable` signals feed the parallel drivers; AwaXe connects enable to
`'1'` explicitly. Startup policy remains in `WarmTdmBoardStartup`.

The parallel drivers have no board identity or power-up timers. Their controls
are already in the timing clock domain:

| Port | Execution contract |
| --- | --- |
| `initRequest` | High executes initialization once and holds completion; low rearms/aborts initialization. |
| `initDone` | Held completion after the final DAC update-clock falling edge; cleared by low request or timing reset. |
| `initIdle` | Acknowledges observing low request/rearming; not the ordinary transaction-FSM idle indication. |
| `outputEnable` | Permits normal updates; initialization itself does not require it. |

The board combines synchronized parallel acknowledgements with serial-engine
acknowledgements. The rail-qualified controller waits for every engine to rearm
before issuing another request, including when the timing clock has stopped.
The legacy fast driver can still accept ordinary updates while its timer runs;
the row driver waits for its startup initialization before normal operation.

`FastDacDriver.INIT_FROM_RAM_G` selects the legacy logical-row-zero RAM values
or fixed `0x2000` initialization. `SEPARATE_SEL_G` on both parallel drivers
selects the existing separated IQSEL/strobe edges used by BICEP; legacy
integrations retain their existing pin sequencing. These describe execution
and device-interface behavior rather than board power policy.

`FeSpi.AUTO_INIT_G` selects host-only or initialized serial DAC operation.
`SerialDacDriver` (formerly `BicepDacSpi`) executes the device reset/reference/
programming sequence; `AD5542_G` selects the eight TES DACs instead of the two
AD5679R devices. Device reset/LDAC delays remain inside that serial engine.

Startup policy and selection follow the [SURF VHDL conventions](submodules/surf/docs/vhdl-conventions.md):
behavior lives in `RegType`/`comb`/`seq`, and functional decisions are registered.
Raw rails and lock first pass through synchronizers. If a synchronized
prerequisite or power request is low before AXI edge N, the board publishes
inhibited enable and hardware-clear after N. `WarmTdmConfig` consumes that
clear at N+1; `FeSpi` applies the inhibited relay/LDAC selection after N+1.
Parallel engines receive enable through the timing-domain synchronizer.
The sequencer receives the registered all-rails qualification one AXI cycle
after it is computed. FE status reduction and the board's all-engine reduction
each add one AXI cycle; the return-to-zero handshake tolerates these delays.
Already accepted serial transfers still drain before reporting idle.

`WarmTdmDacHandshake` implements the shared board-level bridge: BICEP request
and enable levels pass through two timing-domain synchronizer stages; idle/done
levels return through two AXI-domain stages and a registered all-engine
reduction. `NUM_TIMING_DACS_G` is one for `RowBoard` and four for `ColumnBoard`.
Column SPI idle/done already use AXI and join only the reduction register; the
row board leaves those optional inputs at their all-ready defaults. The bridge
also owns Rev1's two-second timing-domain startup delay, repeated after timing
reset, and its always-enabled normal outputs. Sequencing, error handling and
physical output gating remain in the board startup controller and DAC engines.
Neither synchronizer advances when its destination clock is stopped.

FE relay/LDAC selection samples controls on each AXI rising edge. A host control
register update therefore reaches the pins on the following edge. Those pin
registers keep sampling through AXI reset: resetting them to their configuration
initializers would incorrectly repeat the legacy cold-start LDAC pulse.
`SerialDacDriver.initIdle` is registered from resolved next state, keeping it
aligned with completion and cancellation without adding a handshake cycle.

### BICEP DAC startup

This interface is implemented on `bicep-support`; legacy targets retain their
one-shot startup and existing register map. BICEP capability bit 2 advertises the
new controls. All following offsets are relative to `WarmTdmConfig`:

| Offset | Access | Field |
| --- | --- | --- |
| `0x3C[0]` | RW | `DacOutputEnable`, explicit output request; resets off |
| `0x40[0]` | RO | `DacReady`, initialization and settling complete |
| `0x40[1]` | RO | `DacOutputsEnabled`, qualified enable driving amplifier/SLEEP controls |
| `0x40[2]` | RO | `DacInitRequest`, held until power/timing loss or initialization fault |
| `0x40[10:8]` | RO | State: 0 off, 1 qualify, 2 initialize, 3 settle, 4 ready, 5 fault |
| `0x44[5:0]` | RO | Sticky faults: qualification timeout, initialization timeout, rail loss, timing loss, serial error, completion lost |

`WarmTdmDacStartup` runs on the live AXI clock. The analog-power request defaults
on at configuration and AXI reset; software can turn it off with `AnaPwrEn=0`.
After an analog-power request,
all 11 synchronized rail-good bits, actual analog enable, timing lock and **every
engine's idle acknowledgement** must remain good for 2 seconds. Qualification
and initialization each have a 5-second timeout. Timings are compile-time policy
at 125 MHz, with shorter simulation values; they are not measured board ramp
limits. An engine must acknowledge the low request before it can accept another
high request, even if its timing clock stopped partway through initialization.
Completion is synchronized back to AXI; a further 1 ms settling wait precedes
`DacReady`.

The row engine loads all 32 outputs with `0x2000`; the four column fast-DAC
engines load all eight outputs each with `0x2000`, independent of old RAM contents.
BICEP row sequencing separates IQSEL changes from falling write strobes, and
column updates retain IQSEL through clock pulses. Neither engine performs normal
manual/timed updates while outputs are disabled. Initialization finishes only
after both update-clock pulses have fallen.

On `bicep-support`, `ColumnBoard` instantiates `FeSpi` for the front-end
serial DACs. It owns the slow-DAC and TES SPI engines, TES relay/LDAC registers,
and board-specific reset and output gating. The board crossbar retains the
existing FE SPI (`0xC0800000`), TES controls (`0xC0900000`) and TES SPI
(`0xC0901000`) windows. All subsystem controls/status use `axilClk`; idle/done
require both serial engines, while either engine can report an error. The legacy
profile retains host-driven SPI, reset/LDAC defaults and the TES power-up pulse;
its startup status is idle=1, done=0, error=0.

The BICEP profile instantiates `SerialDacDriver` inside `FeSpi`, using the existing
SURF SPI engine and shadow-address layout.
It releases the two AD5679R-2 resets, waits 1 ms, sends `0x700001` to each chip,
then sends write-and-update zero codes to all 16 channels on each. This implements
the schematic's external 2.5 V reference with GAIN low. Reset restores midscale
and the internal reference; therefore host reset/reference commands are rejected.
Firmware cannot remove reference contention before it gains control of the
populated hardware. See [ADI's reference/reset description](https://www.analog.com/media/en/technical-documentation/data-sheets/AD5674-5674R-5679-5679R.pdf),
page 28. All eight AD5542 TES input registers receive zero, then LDAC is pulsed
low for 1 ms. FE LDAC stays high because each command updates its DAC directly.

The serial wrapper owns each SPI engine during startup. Host writes require
initialized, enabled outputs; premature writes and startup-owned commands return
SLVERR. Reads return existing shadow contents once initialized. A transaction
already in progress drains before another initialization starts, including after
power loss. Serial completion acknowledges emitted bits, **not device readback**;
an absent DAC cannot be detected by these write-only buses. The controller's
serial-error bit covers transport responses, not analog verification.

Sleep stays asserted and amplifiers remain disabled until software writes
`DacOutputEnable=1` **after** readiness. Early requests are discarded, and saved
configuration must not restore this enable. The low-level Python profile marks
it `NoConfig`. Rail/timing loss revokes output enable on the AXI domain, clears
the request and starts initialization again when prerequisites recover. It never
automatically re-enables outputs. Timeout/serial faults require analog off/on;
that action also clears sticky diagnostics. A missing initial timing clock now
produces a qualification timeout even though analog power cannot yet turn on.
The synchronizers qualify sampled levels; they do not capture every narrow glitch.

`DacReady` describes programmed state, not electrical acceptance or the fast-DAC
wake-up transient after SLEEP release. Confirm output settling on the bench before
starting acquisition. Row permutation, column functional conversions and the full
BICEP Python board tree remain separate unfinished work. These are development
images; the new automatic initialization itself writes DACs after analog enable.

### BICEP external timing budget inputs

No routed trace-length or cable-skew budgets are available. The following device
limits establish the remaining budget calculations, without assuming zero board
skew or applying fabricated I/O delays:

| Interface | Device limit and board term still needed |
| --- | --- |
| AD9681 data/FCO relative to DCO | At 125 MSPS in two-lane, 16-bit DDR framing, `tSAMPLE/16=0.5 ns`; data and frame transitions are specified at `0.2..0.8 ns` after DCO. Add signed data-minus-clock flight-time bounds: input min `0.2+deltaMin`, max `0.8+deltaMax`, for each DCO and both DDR edges. The 90 ps lane offset and configured output phase/mode must be included consistently. |
| AD9767 parallel inputs | Data setup 2 ns, hold 1.5 ns; WRT/CLK pulse width at least 3.5 ns. IQSEL changes only with IQWRT/IQCLK low and at least 0.5 ns after their falling edges. For a forwarded capture strobe, output max is `2+deltaMax` and min is `-1.5+deltaMin`, where delta is data flight time minus strobe flight time. SEL/strobe relationships need their own checks. |
| Timing link | Use the emitted 625 MHz bit-clock/125 MHz word-clock relationship, compensated RX phase, serializer clock-to-output, receiver setup/hold, cable pair skew and IDELAY acquisition range. A cable length by itself would not establish pair skew. |

Sources: [AD9681 Rev. D, Table 4 and Figures 3–5](https://www.analog.com/media/en/technical-documentation/data-sheets/ad9681.pdf),
[AD9767 Rev. G, Table 3 and Figure 64](https://www.analog.com/media/en/technical-documentation/data-sheets/ad9763_9765_9767.pdf).
For a chosen skew envelope, verify the corresponding generated strobes, min/max
I/O timing, minimum pulses and delay-tap margins in Vivado and on the bench.
Pulse-generating state machines are not ordinary free-running forwarded clocks;
model their actual edge relationships. Until those bounds and reports exist,
external timing and the inherited 1G fabric-reference warning remain open.
