# Software Deep-Dive Guide

Supplementary reference for AI agents working on warm-tdm software. For the project overview, see the root [`AGENTS.md`](../AGENTS.md).

## Supported boards and maintained entry points

The supported Python board devices are `Rev1ColumnBoard`,
`Rev1ColumnAwaXeBoard`, `Rev1RowBoard`, `BicepColumnBoard` and `BicepRowBoard`. Removed legacy
ColumnModule/RowModule board constructors are not alternative supported
configurations. Validate release packaging and CLI choices against the selected
candidate; existing bitfiles still require a matching register tree.

Use `software/scripts/warmTdmServer.py` (`--gui` for the server GUI).
`warmTdmGui.py` launches the same implementation with the GUI enabled;
`warmTdmClientGui.py` connects a remote display. See the [entry-point index](README.md)
and [notebook run workflow](../docs/notebook-runs.md).
`GroupConfig` carries column/row board counts, `maxRows` and host; logical-row
mapping is separate from physical row/chip select topology. Group variable
implementations live in `_GroupVariables.py` and tuning algorithms in `tuning/`.

On `channelization`, the server accepts opt-in `--srp-debug`, `--rssi-debug` and
`--transaction-debug` transport logging flags. These also print a `server_ready`
JSON record with startup settings and serialization flags; `--transport-diagnostics`
prints that record without enabling DEBUG logging. `--column-mode stock|batched|sequential`
optionally overrides `ColumnBoard[0].forceWaitEach` before startup (`stock` keeps
the driver setting). Use `--no-initRead` and leave polling off for first-request
experiments. See the [hardware handoff](../docs/plans/register-timeout/hardware-handoff/README.md)
for commands and capture procedures. Ordinary startup defaults are unchanged.

The maintained `_WarmTdmCore.py` and `_WarmTdmCommon.py` names now refer to the
active implementations after their `2` suffix was removed. Old cleanup lists
naming those files describe deleted legacy versions and must not be used as
instructions to delete the current drivers. Supported front ends still use
shared SURF DAC drivers; removing legacy boards does not resolve the remaining
AD5679R work on [#103](https://github.com/slaclab/warm-tdm/issues/103).

## BICEP monitoring

`warm_tdm.WarmTdmCommon(boardType='Bicep')` provides `Pac1954_U26`, `Pac1954_U28`,
`Tmp451` and BICEP XADC/BoardTemp mappings. `WarmTdmCore(boardType='Bicep')` forwards
the same profile to common configuration and timing. Defaults retain the legacy
tree. `BicepColumnBoard` and `BicepRowBoard` assemble the application profiles
described below. Automatic carrier compatibility checks remain separate work.

`WarmTdmCommon.BoardMonitor` is a live view of the existing sensor drivers:

- `Temperatures`: FPGA XADC and TMP451 temperatures, board TMP451 temperature,
  thermistor voltages and thermistor temperatures.
- `FpgaSupplies`: XADC `VccInt`, `VccAux` and `VccBram` voltages.
- `Rails[0]`–`Rails[7]`: rail name, bus voltage, sense voltage, current and power;
  U26 channels first, then U28 channels, in each chip's channel order.

Measurement `get(read=True)` reads hardware through the source driver.
`get(read=False)` and `value()` return cached data without I/O. The view also
supports native Rogue polling and bulk reads, including `ReadDevice(True)` on
its subgroups. `ReadMeasurements()` refreshes each distinct source block once
and returns the `temperatures`, `fpgaSupplies` and `rails` dictionaries. A
single PAC measurement read refreshes the chip and fetches only the requested
data register. A TMP measurement read acquires only its temperature pair.
Use the aggregate command when reading several related values to avoid
repeating the acquisition sequence.

On this branch, the former `SnapshotValid`, `LastUpdate` and `LastError` fields
have been removed. There is no board-wide snapshot or rollback: values from
different chips may have different acquisition times. Read errors propagate
to explicit callers; background polling reports failures through Rogue's log.
A failed PAC/TMP acquisition invalidates the selected measurements. A range
change invalidates affected cached readings. Invalid or unread values yield
NaN until a successful read. Unknown shunts and disabled PAC channels also
yield NaN. XADC values retain the source driver's cache semantics. Cached
data alone does not establish freshness or rail health.

With the common device attached to a running Rogue root:

```python
view = common.BoardMonitor
voltage = view.Rails[0].BusVoltage.get(read=True)
cached_voltage = view.Rails[0].BusVoltage.get(read=False)
overview = view.ReadMeasurements()  # temperatures, fpgaSupplies, rails
view.Temperatures.ReadDevice(True)  # refresh only the temperature view
view.Rails[0].Current.setPollInterval(1.0)
root.PollEn.set(True)
```

PAC1954 and TMP451 use ordinary RemoteVariables for raw registers and
LinkVariables for engineering conversions. Each driver's `readBlocks()` owns
its locked acquisition sequence. Both overrides use the companion Rogue
`@pr.pollWithReadBlocks` decorator. For each enabled sensor, the poller
passes its due Blocks to `readBlocks(recurse=False, blocks=...)` once per
batch. For an explicit `ReadDevice(True)` or `readAndWaitBlocks()` on a
monitor view, BoardMonitor groups the selected links by source device.
Recursive reads from an ancestor already visit those sources directly,
so the view skips a second acquisition. Other devices retain direct
Block polling unless they opt in.

BICEP boards require a Rogue build with `pyrogue.pollWithReadBlocks`,
even when polling is disabled. Releases through 6.17.0 lack this decorator.
Use [Rogue PR #1635](https://github.com/slaclab/rogue/pull/1635) or a build
that includes the decorator. The `slac-rogue` minimum in `conda.yml` alone
does not guarantee this feature. On unsupported builds,
constructing `Pac1954` or `Tmp451` raises `RuntimeError` with the detected
version and required feature. Rev1 boards use different monitors.

Polling remains opt-in for these sensors. Enabling polling on an engineering
link propagates its interval to the raw dependencies. To slow or stop all
active dependency polls on a chip, use its device-level `setPollInterval()`:

```python
common.Pac1954_U26.setPollInterval(0)  # stop this chip's active polls
```

Linked interval propagation only requests faster dependency polling;
`root.PollEn` controls polling globally. Each due batch performs at most one
measurement acquisition per chip, even when several of its blocks are due.

PAC acquisition issues REFRESH_V, waits at least 1 ms, reads the latched
configuration/ranges and then the requested registers of enabled channels.
REFRESH_V preserves accumulators and can activate pending control settings.
`Refresh()` explicitly applies pending settings and resets accumulators,
then waits 1 ms. Seven-byte accumulators are not mapped. Whole-device
acquisition selects only measurement registers. Read-clear alert status and
configuration writes remain explicit. The source commands
`common.ReadMonitors()`, `common.Pac1954_U26.ReadMeasurements()` and
`common.Tmp451.ReadTemperatures()` remain available.

TMP451 reads each high/fractional byte pair consecutively under a driver lock,
including extended-range conversion. Configuration/limit writes use their
separate write addresses. No startup writes change thermal thresholds. Wait
for a new conversion after changing temperature range. Posted raw expert
writes bypass the read sequence and must not run concurrently with acquisition.

BICEP defaults use these shunt resistances in channel order:

| Monitor | Rails | Shunts (mohm) |
|---|---|---|
| U26 | 1.0VD, 1.8VD, 3.3VD, AUX_3.3V | 25, 25, 25, 25 |
| U28 | 3.5VA, 2.0VA, 5.3VA, negative converter input | 25, 25, 25, 50 |

The FPGA board BOM ML-261-704-03-C00 lists R187 and R197A–F as
WSK2512R0250DEA (item 97) and R237 as WSK2512R0500DEA (item 115).
These nominal values agree with the schematic symbols. The summary table
on PDF p10 instead gives 10 mohm for 1.0VD and 50 mohm for 1.8VD and 2.0VA.
The change from 50 to 25 mohm doubles reported current and power on 1.8VD
and 2.0VA for a given raw sample. Voltage readings are unchanged.
Actual fitted values still need bench confirmation.

Override with `pacShunts=[[...four U26 resistances...], [...four U28 resistances...]]`
in **ohms** on the BICEP board, common or core constructor. Top-level `None`
selects the defaults; an explicit `None` for a chip or channel leaves its shunt
unknown and produces NaN current/power while retaining bus/sense voltages.
U28 channel four measures the negative converter's **input**, not its negative
output voltage.

On BICEP C00, `Ltc4151_Analog` monitors J8 pin 1 (12VA, U19A at `0x6f`)
and `Ltc4151_Digital` monitors J8 pin 2 (12VD, U19B at `0x6a`). Both use
20 mΩ shunts (R116A/B). Rev1 uses the opposite address assignment.
Earlier BICEP software through `ba8b14ef` used the Rev1 labels. Swap the
two LTC4151 labels when interpreting those BICEP logs. The
[firmware offsets](../firmware/FIRMWARE_GUIDE.md#bicep-power-and-temperature-monitoring)
and PAC1954 channel names are unchanged.

BICEP local thermistor channels are `[0, 8, 1, 9, 2, 10]`, front-end channels
`[3, 11]`. `BoardTemp` and `BoardMonitor.Temperatures` expose
`LocalThermistor0`–`5` and `FeThermistor0`–`1` in degC, alongside
`LocalThermistorVoltage0`–`5` and `FeThermistorVoltage0`–`1` in volts.
The BICEP defaults use nominal 10 kohm thermistors at 25 degC with Beta 3750 K,
provisionally assuming the same thermistors as the older board. Divider values
follow FPGA schematic PDF p43 (1.0 V, 10 kohm pullups) and column PDF p8 / row
PDF p73 (56.2 kohm pullups to `V3_3VAD`, treated as nominally 3.3 V). These are
nominal temperature estimates, not a measured calibration or confirmation of
the fitted thermistor part. Rev1 conversions are unchanged.

Optional `localThermistorCalibration` / `feThermistorCalibration` dictionaries
override the corresponding defaults; `None` selects the defaults. They contain
`excitation` (V), `seriesResistance` and `nominalResistance` (ohms at 25 °C),
and `beta` (K). The model assumes the thermistor to ground and series resistor
to excitation;
out-of-range divider voltages return NaN. Confirm population before calibration.

## Power-sync profiles

Both Rev1 and BICEP expose `TimingTx.PwrSyncInit` at `0x88[10:8]`, reporting the
firmware's `PWR_SYNC_INIT_G` reset mask in C/B/A bit order. Current reworked C00
BICEP targets use `0b110`; a future all-HIGH circuit can use `0b111`. Rev1 reports
its fixed `0b100` reset mask. See the
[firmware contract](../firmware/common/TimingProtocol.md#power-sync-outputs).

Software reads the compiled mask directly. There is no constructor mask,
validity flag, or fallback for older images; matching firmware is required.
All three-bit masks, including zero, are valid. Read errors propagate without
issuing mode writes. These read-only `NoConfig` fields describe the firmware,
not an independently detected physical board revision.

`PwrSyncStaticLevels.get()` provides the operating levels used by
`Group.PowerSupplySynchronized=False`: the compiled mask for BICEP, or the
established all-LOW unsynchronized policy for Rev1. Rev1's reset level for C
remains HIGH; the new readback does not change that operating policy.
`True` selects OSC on all three groups. `TimingTx.setPowerSync()` stages all
fields and commits one mode word, avoiding invalid intermediate combinations.
Mixed profiles can coexist in a group. Neither operation changes analog power
enable. `write=False` uses cached readback and performs no bus transactions;
read `PwrSyncInit` first when staging settings for a newly connected image.

Raw `PwrSyncA/B/C` retain numeric LOW/HIGH/OSC modes. The BICEP hardware guard
rejects a static choice that conflicts with the compiled profile. Firmware must
be built for the actual board circuit; changing software cannot change FPGA
startup levels.

## Bicep column front end

Use `warm_tdm.BicepColumnBoard` with `warm_tdm.BicepColumnFeb`. The server/GUI
selection is `--columnBoardType Bicep --columnFrontEnd BicepColumnFeb`; both options
are required together at the CLI boundary. For the current integer-PID development
targets use `--rowAddrBits 7 --maxRows 128`. A standalone column setup can use
`--rowBoards 0`, or select the Bicep row profile described below.

The Bicep selection starts without bulk `initRead`: serial-DAC accesses are
rejected by RTL until rail-qualified initialization completes. For direct Rogue
use, construct the root with `initRead=False, initWrite=False, pollEn=False`.
Firmware defaults `AnaPwrEn` on and enables the analog rails once timing-clock
lock is present. Tree initialization does not issue power or legacy DAC commands.
Follow the [DAC startup contract](../firmware/FIRMWARE_GUIDE.md#bicep-dac-startup):
check power status and readiness/faults, then explicitly enable outputs. If power
was disabled in software, set `AnaPwrEn=True` to request it again.
`InitDacAdc` performs ADC setup/alignment only; DAC reset, reference setup and
zeroing are owned by RTL. The ADC alignment result still needs inspection before
acquisition. These remain development profiles pending hardware acceptance.

| Device/control | Physical mapping |
|---|---|
| `Sq1BiasDac`, 0xC0800000 | SYNC0, channels 0..7 = slow SQ1 P; 8..15 = N |
| `SaBiasOffsetDac`, 0xC0800400 | SYNC1, channels 0..7 = SA bias; 8..15 = offset |
| `SaBiasOffset.BiasVoltage[i]`, `OffsetVoltage[i]` | Actual single-ended DAC voltage; analog buffers produce +/-V |
| `SlowSq1Bias.VoltageP/N[i]`, `Voltage[i]` | Optional slow-path DAC legs and P-N difference; no runtime source selection |
| `TesBias`, 0xC0900000 | DAC data at +0x1000+4*i, relay bits at +0x100, LDAC at +0x104 |
| `SAFb`, `SQ1Fb`, `SQ1Bias` | Existing fast-DAC banks, column index unchanged |

`SaBiasOffset.BiasCurrent` retains microamp units and the familiar group-level
controls. Offset P/N arrays describe the physical opposite-polarity amplifier
legs; they do not refer to two independent DAC channels. Fast SQ1 bias is the
drawn resistor population (`AnalogFrontEnd.Sq1BiasSource='Fast'`, read-only).
Slow-path voltage controls expose the otherwise disconnected DAC for bring-up.

`TesBias.BiasCurrent[i]` is positive P-to-N current in microamps for the drawn
onboard direct path. `Delatch=True` energizes the relay and parallels 412 ohm
with 1.24 kohm; both 500-ohm output filters remain. Negative/unrepresentable
current commands are rejected. The model's `CableR` is the external loop load;
`OutputLimit` defaults to the ideal +5 V rail and can be lowered to measured
amplifier headroom. Predicted current includes this ideal compliance bound,
but is not measured output current. Optional inversion/external TES variants
are not represented by this profile.

TES setters honor `write=False`. Flush staged codes with
`TesBias.writeAndVerifyBlocks()`; all serial writes complete before the common
LDAC pulse, and a failed write does not trigger that pulse. A normal individual
DAC write also pulses LDAC. Delatch changes affect the analog circuit immediately
and do not rescale an already loaded code. AD5679 channels use write-and-update
commands individually; SA/slow-SQ1 updates are not a simultaneous group latch.

The user-selected nominal fast-output resistor values are 3.48k/1k/4.99k per leg
for SAFB/SQ1FB/SQ1Bias. The carrier fast-DAC reference is 1.25 V with 2k FSADJ;
ADC driver gain is 3.65. Rev1 defaults remain unchanged. Current scaling assumes
the documented population and configurable cable load; bleed loading, device
headroom and component tolerances require physical calibration. Source pages
and outstanding population concerns are in the
[schematic follow-ups](../docs/reference/bicep-schematic-intake.md#bcp-08-column-slow-dac-allocation-and-startup).

## Bicep row front end

Use `warm_tdm.BicepRowBoard` with `warm_tdm.BicepRowFeb`, or select
`--rowBoardType Bicep --rowFrontEnd BicepRowFeb`. These options are paired at the
CLI boundary, independently of the column profile. For the current Bicep targets,
set `--rowAddrBits 7 --maxRows 128`. The board constructor forwards PAC shunts and
thermistor calibration parameters to its Bicep common/core profile. It defaults
to a follower without Ethernet; HardwareGroup supplies the appropriate role.

The tree exposes the existing PRBS blocks and `RowDacDriver`, with 32 physical
RS outputs and a separately sized logical RowMap. `Amp[0..31]`, FasOn/FasOff and
ManualSet all use physical RS numbering; only RTL applies the carrier-DAC
permutation. `ZeroFastDacs` explicitly selects manual mode and writes midscale
to every FasOff entry outside a run. Constructing or initializing the tree does
not request analog power or enable outputs; use the common DAC startup contract.

The nominal DC model uses the carrier's 1.25 V reference, 2 kohm FSADJ and
24.9 ohm termination, giving 20 mA full-scale DAC current. ROW p9 and the repeated
channel sheets show gain `1 + 402/100 = 5.02`, three 49.9 ohm filter resistors and
1 kohm series resistance per leg, plus 49.9 kohm from each output to ground.
The conversion includes that bleed current. `CableR` represents the external
differential loop resistance (default 120 ohm); configure it for the installation.
Capacitor transients, amplifier limits and component tolerances are not modeled.
These are nominal conversion defaults, not measured calibration.

## Package Structure

Two Python packages work together:

| Package | Location | Scope |
|---------|----------|-------|
| `warm_tdm` | `firmware/python/warm_tdm/` | Low-level PyRogue device drivers mapping FPGA registers |
| `warm_tdm_api` | `software/python/warm_tdm_api/` | High-level control, tuning, data, GUI |

`warm_tdm_api` also contains the `operations` subpackage
(`software/python/warm_tdm_api/operations/`): the **client-side operational
layer** for running the system from a notebook, script, or production tooling —
session/board management (`Session`), data acquisition (`take_raw`, `take_data`),
hardware setup helpers (`setup_mux`, `stop_and_zero`, `set_cryo_resistance`), stream
reading (`StreamReader`), pure channel helpers (`channels.py` — addressing,
identifiers, dead masks), raw→physical unit conversions (`unit_conversions.py`),
and offline analysis/plotting (`plot_stream_data`, `analyze_pair`). It drives the rogue tree
remotely and is deliberately kept distinct from the pyrogue-tree device modules
(`_Group`, `_SaTune`, …). See [`docs/operations-api.md`](../docs/operations-api.md)
for the how-to-use reference. It is **not** auto-imported by `warm_tdm_api` (so the
server import path stays free of matplotlib/scipy); import it explicitly:
```python
import warm_tdm_api.operations as ops

# Hardware-coupled ops live on a Session. Establish a default for notebook use:
sess = ops.connect(host='localhost', port=9099)   # or ops.use(existing_client)
sess.setup_mux()
sess.take_raw(0)
# ...or via the convenience shims that delegate to the default Session:
ops.take_raw(0)
```
The `Session` is an ordinary object (not a global singleton) bound to **one
`Group`**: tests and multi-system code construct their own
`ops.Session(client.root.Group)` and call methods on it directly, while
`connect()`/`use()` cache a process-wide default for the free-function shims.
Binding to the Group (not the client) is deliberate — it is the topology unit,
and it is what makes the layer multi-Group-ready (a future `Instrument` holds one
Session per Group). Per-Group topology (channels-per-board, board maps) is
**derived from the bound Group**, not hardcoded; the timing coordinator is always
`ColumnBoard[0]`. The client/server seam is unchanged: `warmTdmServer` owns the
real `GroupRoot`+ZmqServer, and `Session` drives the `VirtualClient` mirror over
ZMQ. This subpackage was formerly the standalone `warm_tdm_jupyter` package.

Keep operations client-side while runtime editability matters: changing a
server-owned method requires restarting the server and rebuilding its state.
Move a capability onto `Group` when it needs server-side execution or state,
such as a continuous process, GUI control, or serialized configuration. Retain
a thin operations delegator when making that move. Both `warm_tdm_api` and
`warm_tdm` contribute nodes to the same tree; choose placement by which node
owns the capability. [Issue #83](https://github.com/slaclab/warm-tdm/issues/83)
tracks future graduations; [#80](https://github.com/slaclab/warm-tdm/issues/80)
owns the future multi-Group `Instrument` design.

Both are loaded via `pyrogue.addLibraryPath()` in scripts:
```python
pyrogue.addLibraryPath(f'../python/')            # warm_tdm_api
pyrogue.addLibraryPath(f'../../firmware/python/') # warm_tdm
pyrogue.addLibraryPath(f'../../firmware/submodules/surf/python')
```

## Device Tree Hierarchy

The maintained drivers are `warm_tdm.WarmTdmCore` and
`warm_tdm.WarmTdmCommon` (formerly the `*2` classes). The common-register
subtree is now `WarmTdmCore.WarmTdmCommon`. Update older scripts and saved
YAML configuration keys from `WarmTdmCommon2` to `WarmTdmCommon`; the register
addresses are unchanged. The original legacy implementations have been removed.

```
GroupRoot (pyrogue.Root)
└── Group (pr.Device)
    ├── HardwareGroup (pr.Device)
    │   ├── SrpRssi (UdpRssiPack, port 8192)
    │   ├── DataRssi (UdpRssiPack, port 8193)
    │   ├── ColumnBoard[0..N] (warm_tdm.Rev1ColumnBoard or variant)
    │   │   ├── WarmTdmCore registers
    │   │   ├── DataPath
    │   │   ├── AdcDsp[0..7]
    │   │   ├── FastDacDriver
    │   │   └── Amplifiers, TesBias, etc.
    │   └── RowBoard[0..N] (warm_tdm.Rev1RowBoard or variant)
    │       ├── WarmTdmCore registers
    │       ├── TimingTx (coordinator only)
    │       └── RowDacDriver
    ├── GroupLinkVariables (cross-board array access)
    ├── SaTuneProcess
    ├── Sq1TuneProcess
    ├── FasTuneProcess
    └── DataWriter (StreamWriter)
```

## HardwareGroup and Connectivity

`HardwareGroup` (`firmware/python/warm_tdm/_HardwareGroup.py`) manages UDP connections:
- **SRP port 8192** — Register access (RSSI+SRP protocol over UDP)
- **Data port 8193** — Streaming data (RSSI+SSI over UDP, jumbo frames)

The coordinator board (RING_ADDR_0) bridges Ethernet to the PGP ring. All boards in the group are accessed through the coordinator's Ethernet interface — the PGP ring router distributes register transactions to each board by ring address.

Connection modes:
- **Hardware**: `UdpRssiPack` to real hardware IP
- **Simulation**: `--simManifest /path/to/sim-manifest.json` selects the matching
  board/front-end classes, PID, row depth, transport and TCP endpoints. Structural
  CLI overrides are rejected; `--maxRows` may reduce the elaborated row depth.
  The launcher checks the running simulator's build digest before initializing
  the DUT. See [WarmTdmSystemSim](../firmware/simulations/WarmTdmSystemSim/README_cosim.md).
  Historical `--sim` clients remain available for separately configured benches.
- **Emulation**: `MemEmulate` provides register-memory plumbing without analog/RTL behavior

## GroupLinkVariable Pattern

The classes in `software/python/warm_tdm_api/_GroupVariables.py` provide
array-style access across boards. Scalar-column groups, board-array groups, and
per-row fast-DAC tables have distinct dependency layouts. For example:

```python
group.SaBiasCurrent.get(index=0)  # Explicit read of column 0
group.SaBiasCurrent.get()         # Refresh enabled columns; return all columns
```

Whole-array reads use the column mask to select refreshes; disabled entries may
be cached. Explicit indexed reads still read the requested column. Writes are
masked, and `FastDacVariable` uses `(column, row)` indices. See
[Group variable I/O contracts](../docs/design/group-variables.md) for batching,
dependency ownership, normalized PID gains, and the legacy TES-write limitation.

## Tuning Processes

Tuning algorithms are implemented as PyRogue Process devices in `software/python/warm_tdm_api/`:

| Process | File | Purpose |
|---------|------|---------|
| SaTune | `_SaTune.py` | SA (Series Array) amplifier tuning — finds optimal bias point |
| Sq1Tune | `_Sq1Tune.py` | SQ1 (first-stage SQUID) tuning — optimizes feedback |
| FasTune | `_FasTune.py` | FAS (Flux-Actuated Switch) tuning |
| SaOffset | `_SaOffset.py` | SA offset determination |
| Sq1Diag | `_Sq1Diag.py` | SQ1 diagnostic sweeps |
| TesRamp | `_TesRamp.py` | TES bias ramp for IV curves |

Process lifecycle:
- Inherit from device base and implement `_process()` method
- Started via command (e.g., `Group.SaTuneProcess.Start()`)
- Progress tracked via status variables
- Can be stopped mid-execution

SA and SQ1 `Plot`/`MultiPlot` reads build independent Matplotlib figures. Once
returned, a figure must not be modified by a later getter: PyRogue dependency
updates and explicit client reads can overlap, and ZMQ serializes results after
the getter returns. `EnablePlots=False` retains the last completed figure and
skips plot construction; it does not disable tuning or result publication.
For notebook-only plotting, disable server plots and use
`ops.plot_sq1curves(sq1_out, cols=..., rows=...)` on the returned tuning data.

### FAS commissioning

`FasTuneProcess` supports stopped one-level and two-level row maps. It uses
`RowReadoutOrder` and `RowMap` to actuate physical outputs through
`RowDacDriver.manual_set()` and measure the nulled SA-feedback response.
The active map entries automatically select the topology on every run; the
same `session.fas_tune()` call or GUI Start button handles either configuration
without a mode flag. One-level maps use the row-select sweep. Two-level maps
find an RS/CS bootstrap pair with a two-dimensional grid, refine both axes,
and check final shared currents in all four on/off states before programming.
`FasOff` is never changed and must already provide isolation.

Run it through the operations API after SA tuning:

```python
import warm_tdm_api.operations as ops

session = ops.use(client)
session.sa_tune()
fas_result = session.fas_tune()
```

Timing must already be stopped. Sweep bounds, settling delay, servo values,
and two-level response/isolation thresholds must be established on the
applicable cryogenic hardware. For an existing 8×10 map, setting
`session.group.RowReadoutOrder.set([10, 11, 12, 13])` tunes RS 0–3 with shared
CS 11 without remapping logical rows. Discovery needs no prior on-currents.
It records grids in `FasDiscoveryOutput`, curves in `FasTuneOutput`, and final
pair checks in `FasValidationOutput`. Pass `SetAfterFinish=True` to program
only after all requested rows pass. Physical lines shared with inactive rows
also affect those rows when programmed; only requested rows are measured.

The [FAS design record](../docs/design/fas-tuning.md) explains the temporary
`ManualSet` register, discovery algorithm, cancellation behavior, and limits. Hardware
acceptance remains on [#99](https://github.com/slaclab/warm-tdm/issues/99).

For software-clocked TES bias sine/square generation, configuration migration,
and Stop/error behavior, see [Software TES bias waveforms](../docs/tes-bias-waveform.md).

## Data Streaming

Data flows from FPGA → host via:
1. `EventBuilder` (firmware) packs DSP output into AXI-Stream frames
2. PGP ring transports frames to coordinator (each board's data tagged with its
   ring address in `tDest[6:4]`; stream type in `tDest[3:0]`)
3. Coordinator's Ethernet bridge sends frames via RSSI/UDP to host
4. `DataRssi` on port 8193 receives frames (one RSSI link carries all boards)
5. Host demuxes by board (`application(dest=index)`) then by stream type; readout
   → `DataWriter` file channel 9, PID-debug → channels 0–7, config → channel 255
6. `DataWriter` (pyrogue StreamWriter, at `GroupRoot`) records to file; readers in
   `operations/streamreader.py` demux the channels back out

Frame formats defined in `warm_tdm._DataFormats` (`DataReadout`, `PidDebug`).

**Full channelization** — the end-to-end TDEST scheme (per-board stream tagging,
the ring board tag, host demux, file-channel layout, the multi-board file-channel
collision, and the migration plan) is documented in
[`firmware/common/DataChannelization.md`](../firmware/common/DataChannelization.md).
Read it before touching stream wiring or adding a data format.

## Configuration Management

- **Save/Load**: `GroupRoot.SaveConfig` / `GroupRoot.LoadConfig` (standard PyRogue YAML)
- **GroupConfigs** (`_GroupConfig.py`): Manages hardware configuration profiles (IP, board counts, board classes)
- **Config files**: Measurement snapshots live in each run’s `config/` directory;
  see [notebook runs](../docs/notebook-runs.md).
- **ConfigSelect** (`_ConfigSelect.py`): UI for choosing between saved configurations

## GUI Architecture

- Framework: PyDM (Python Display Manager) + PyQt
- Main display: `software/python/warm_tdm_api/widgets/_warm_tdm_display.py`
  (`WarmTdmDisplay`), used by both the server GUI and remote GUI client
- Widget modules in `software/python/warm_tdm_api/widgets/`:
  - `_warm_tdm_display.py` — Main display container
  - `_control_tab.py` — Hardware control panel
  - `_tuning_tab.py` — Tuning process controls
  - `_waveform_tab.py` — Real-time waveform display
  - `_pid_lock_tab.py` — Live multi-channel PID feedback, flux count and error

The Python display uses a local light palette with white plot surfaces, subdued
axes/grids and dark labels. Shared styling lives in `widgets/_plot_style.py`;
`LightPlotter` applies it to incoming tuning and waveform figures while preserving
their data and trace colors. The PID monitor assigns colors by channel and uses solid DAC / dashed
full-feedback traces in Both mode. Styling does not change global Matplotlib
or PyQtGraph defaults.

FAS Tuning places its two-column process controls in a scrollable left pane.
The right pane has separate **Sweep**, **Tune Summary**, and **Discovery** plot
tabs, with the row selectors on their respective Sweep and Discovery tabs.
Drag the divider to adjust the space allocated to controls and plots.

### PID Lock tab

Use **Add channels…** to search board/column names or enter **global columns**
(`board * 8 + channel`) and **logical rows** as comma-separated indices and
inclusive ranges, e.g. columns `0, 3, 8` and rows `10-15`. The dialog previews the
Cartesian product (18 channels in this example), skips duplicates, and validates
against the server's available rows and columns. Selections are local to each GUI
window and do not change `ConfigSelect` or the legacy monitor's selection.
Logical rows work with flat or two-level physical RowMap configurations.

The sidebar lists only selected channels. **Show** hides/reveals a channel while
retaining its history; **Remove** deletes highlighted entries; **Clear list**
removes all selections. **Overlay** compares channels on common metric plots;
**Separate panels** gives each visible channel its own feedback/error/flux plots
in a scrollable view. Colors identify channels across all plots. In Both mode,
DAC is solid and full feedback is dashed. Detailed plots are limited to **32
selected channels**, with a crowding notice above eight; colors repeat after
eight. Use the sidebar to identify traces rather than a large overlay legend.
Saved selections, a channel heatmap and acquisition-mask presets are not yet
implemented.

Under **Debug stream — per column**, choose one of the selected columns and
explicitly enable/disable its stream. All selected rows on that column share the
same hardware enable. Adding, hiding or removing channels never changes enables.
These enables remain shared across clients; turn off unwanted streams before
removing the last selected row on that column. The monitor does not start timing
or enable PID; it displays visits from the existing run.

The feedback selector offers **DAC + flux jumps**, **Full feedback**, and
**Both**. Feedback is in signed controller DAC-code units, before the output
polarity/offset-binary conversion, with a synchronized mean PID-error trace in
ADC counts per sample. Flux count is a net signed count of configured wrap
periods, not a count of events or a jump rate. An FP wrap period can represent
multiple physical flux quanta through `WrapMultiplier`.

FP full feedback comes directly from the accepted post-visit `sq1FbNewFp`.
Integer full feedback is reconstructed as fractional post-wrap `sq1FbFull +
numFluxJumps * FluxQuantumRaw`; its displayed DAC value rounds that fractional
state. All values come from the same debug frame. The integer path requires
debug v2 or newer for the DAC trace and current v3 firmware for full feedback.
Full feedback is withheld for truncated or saturated integer counts. Feedback
from a disabled PID or masked row is withheld because those debug values can
be computed candidates that were not applied.

The existing `PidDebugger` and `PidDebuggerFp` receivers publish a `Sample` array
on each `HardwareGroup.PidDebug[column].RowPids.PID[row]`, at up to **10 Hz per
row**. Each array holds the header timestamp, identity, feedback, net count,
error and drops from one decoded frame. The existing scalar diagnostics still
update on every received visit. The GUI attaches/detaches listeners directly on
selected per-row Sample variables and their columns' debug-enable variables. It
reuses the shared VirtualClient without stopping it when selections or windows
are removed, bypassing the installed Rogue PyDM plugin's client-stopping channel
teardown. Receive-thread callbacks copy samples into bounded queues; a 100 ms Qt
timer updates histories and draws once per batch. No new stream receiver,
background worker or register polling is added. The legacy
`HardwareGroup.PidLockMonitor` adapter remains available to older clients.

Integer reconstruction and applied-feedback gating use cached DSP settings,
with no additional register transactions for the sample. These settings are
not timestamped in the debug frame: refresh the cache after out-of-band writes,
and interpret samples around configuration changes with care. The GUI keeps
5–600 seconds of bounded history per channel on the hardware timebase. Visible
traces use the latest visible hardware timestamp as a common origin, so a stalled
channel falls behind its peers rather than shifting its final point to zero.
This assumes board timing is synchronized. Pausing freezes all histories; resume,
Clear history, and link transitions reset them. Adding/removing channels leaves
other histories intact; re-added channels wait for fresh samples. A timestamp
reversal resets the shared history, while drop-counter resets clear the affected
channel. Missing samples and increases in debug-drop count break plotted lines.
The list reports per-channel waiting/stale/disconnected status and missing
feedback; selecting an entry shows its net wraps, debug drops and feedback status. This sampled view can miss fast
transients; use recorded debug data for spectral analysis or event counting.

Run `software/tests/rogue_pid_lock_smoke.py` explicitly in a Rogue/PyDM/Qt
environment for a synthetic stream → localhost ZMQ → GUI smoke test. It uses no
hardware. `QT_QPA_PLATFORM=offscreen` supports headless runs;
`PID_MONITOR_SCREENSHOT=/path/to/example.png` saves overlay and separate-panel
examples. The smoke covers integer/FP streams on two boards, independent windows,
column enables, layout changes, pause/resume and removal/re-addition/teardown.

## Key Scripts

| Script | Purpose |
|--------|---------|
| `warmTdmServer.py` | PyRogue hardware server (use `--gui` to launch GUI) |
| `warmTdmClientGui.py` | Remote GUI client (connects via ZMQ) |
| `warmTdmClientCmd.py` | Interactive Python client (`client`, `group`, `sess`, `ops`) |
| `warmTdmServer.py --emulate` | Register-memory emulation (no hardware) |
| `inspect_stream.py` | Summary of recorded readout, integer/FP PID, waveform and config |
| `new_run.py` | Offline creation of a measurement notebook/run directory |
| `check_notebooks.py` | Read-only structure and cleared-output checks for notebook templates |

## Dependencies

Core dependencies from `conda.yml`:
- `rogue` — PyRogue framework
- `numpy` — Array operations
- `pydm` — Display manager for GUIs
- `pyqt` — Qt bindings
- `matplotlib` — Plotting
- `simple-pid` — PID algorithm reference
- `pyzmq` — ZMQ server/client communication

### Carrier names

Board device names use family, daughter-board role, optional front-end variant,
then `Board`: for example, `BicepColumnBoard` and `Rev1ColumnAwaXeBoard`.
The `Board` suffix identifies the complete register tree, while `Feb` identifies
the analog front-end model, such as `BicepColumnFeb`. FPGA size, PID mode and
Ethernet options belong in build target names, not Python class names.

CLI board values name the hardware profile; the option already identifies
Column or Row. CLI front-end values match the Python class names exactly:

| Board option/value | Front-end option/value | Python board class |
|---|---|---|
| `--columnBoardType Rev1` | `--columnFrontEnd Rev1ColumnFeb` | `Rev1ColumnBoard` |
| `--columnBoardType Rev1` | `--columnFrontEnd Rev1ColumnLnTesFeb` | `Rev1ColumnBoard` |
| `--columnBoardType Rev1AwaXe` | `--columnFrontEnd Rev1ColumnAwaXeFeb` | `Rev1ColumnAwaXeBoard` |
| `--columnBoardType Bicep` | `--columnFrontEnd BicepColumnFeb` | `BicepColumnBoard` |
| `--rowBoardType Rev1` | `--rowFrontEnd Rev1RowFeb` | `Rev1RowBoard` |
| `--rowBoardType Bicep` | `--rowFrontEnd BicepRowFeb` | `BicepRowBoard` |

Rev1 with the standard Rev1 front ends remains the default. Front-end names use
family, full role (`Column`/`Row`), optional variant (`AwaXe`/`LnTes`), then `Feb`.
The old `Fpga...` front-end classes/CLI values and abbreviated `BicepColFeb`
value are removed. Update scripts to the names above.

For example, software matching a `BicepK325ColumnInt1G` coordinator and
`BicepK325Row` follower uses:

```bash
python software/scripts/warmTdmServer.py --ip <board-ip> \\
  --columnBoardType Bicep --columnFrontEnd BicepColumnFeb \\
  --rowBoardType Bicep --rowFrontEnd BicepRowFeb \\
  --rowAddrBits 7 --maxRows 128
```

The CLI selects existing firmware interfaces; it does not choose or build an
FPGA image. `--floatPid` corresponds to an `Fp` target; omit it for `Int`.
FPGA part and Ethernet speed remain properties of the loaded image, and
`--ip` addresses the coordinator. `--rowAddrBits` must match the image's RAM
depth; `--maxRows` selects how many logical slots the software uses.
The software defaults are `--rowAddrBits 7 --maxRows 128`, matching the board-top
defaults. Hardware device constructors also default to 128 rows. Targets with
6 address bits need explicit settings; consult the
[target row-depth table](../firmware/targets/README.md#row-depth-and-software-settings).
For example, `Rev1K160ColumnInt1G` uses `--rowAddrBits 6 --maxRows 64`.
Choose a smaller `--maxRows` when only part of that depth is needed. A simulation
manifest supplies the configured width and defaults `maxRows` to its full depth.

The original FPGA carrier is **Rev1**. Use `Rev1ColumnBoard`, `Rev1RowBoard`,
or `Rev1ColumnAwaXeBoard` for its Python devices. These replace the removed
`ColumnFpgaBoard`, `RowFpgaBoard`, and `ColumnAwaXeFpgaBoard` classes respectively.
Update external imports and any configuration paths that used the old classes'
default device names.
The server accepts `--columnBoardType Rev1` and `--rowBoardType Rev1` (the defaults),
plus `Rev1AwaXe` for the AwaXe column variant. The former `FPGA` and `AwaXe`
board-type aliases are removed.
HardwareGroup still names children `ColumnBoard[n]` and `RowBoard[n]`, so saved
configuration paths below them remain stable.

Shared devices (`WarmTdmCore`, `WarmTdmCommon`, `WarmTdmConfig`, `Timing`,
`TimingTx`, and `BoardTemp`) now take `boardType='Rev1'` (default) or
`boardType='Bicep'` instead of the development-only `bicep` boolean.
Board selection is checked at the CLI boundary, and board-specific constructors
pass their fixed profile to the shared devices. The shared constructors do not
repeat that validation; direct callers must supply a supported profile.
`CarrierType` labels are `Rev1`/`Bicep` with unchanged codes 0/1. The Rev1
Python tree still omits the newer identity/status registers for old firmware.
`BicepColumnBoard` and `BicepColumnFeb` provide the column mapping and nominal
conversions. `BicepRowBoard` and `BicepRowFeb` provide the row application tree
and nominal row current conversions.

Rev2 will be a separate board identity even if it shares monitoring or power
hardware with Bicep. It is not an available board selection yet.
Add its explicit hardware configuration when it is defined;
share hardware-specific helpers where the wiring and behavior actually match.
