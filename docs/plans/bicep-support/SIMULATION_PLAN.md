# Warm TDM system simulation implementation plan

Replace `GroupTb` with `WarmTdmSystemSim`, preserve the existing Rev1 simulation,
and add Bicep row/column board assemblies driven through Rogue. A single
configuration file selects the simulated hardware, firmware options, transport
and detector load. The build generates the matching HDL configuration and the
manifest used to construct the software tree.

Implementation is committed at `67805e34`; the fixes below are applied locally
and uncommitted. Vendor qualification remains open.
The [simulation README](../../../firmware/simulations/WarmTdmSystemSim/README_cosim.md)
contains current configuration, launch and scenario instructions. Focused GHDL
behavior/interface checks and a real Rogue tree start/stop with memory emulation
pass. Remote access to `rdsrv419` and `rdsrv401` now works. December 3 runs use
Vivado 2025.1, VCS X-2025.06 and Rogue 6.15.0, with the committed SURF revision
`4cd6479a` and explicit source patches. The concurrently changed local SURF
checkout is not part of those vendor results. Logs, manifests, script hashes,
patches and captures are retained under the ignored local directory
`build-evidence/systemsim-20261203/` and the servers' independent workspaces
under `/u1/bareese/agent-builds/warm-tdm/systemsim-20261203-*`.

The first vendor runs exposed and isolated several fixes: restore SystemVerilog
file types after the pinned SURF I2C loader; give the power-bus register-table
generic arrays explicit bounds to avoid a VCS startup crash; accept deliberate
rejection of early output arming; enable DSP with zero gains for readout; and
drain the final Ethernet batch before closing each capture. Readout under
backpressure also exposed `EventBuilder` emitting headers for discarded frames.
Suppressing all four headers with the existing burn flag passes a focused VCS
regression with 18 dropped events and intact masked recovery; the original RTL
fails recovery. Corrected Rev1 passes its complete scenario, including exact
row masking despite reported FIFO drops; this is functional validation, not a
lossless-throughput result. Bicep basic also passes its corrected acquisition
rerun through the PGP ring. Both multiboard runs were intentionally stopped
when the user requested wrap-up; unfinished checks remain unverified.

| Configuration | Current vendor result | Local evidence directory |
|---|---|---|
| Rev1 basic, corrected | PASS: timing/register transport, ADC alignment, all eight columns and both rows, exact row mask | `rev1-final/` |
| Bicep basic, first scenario | Nine check groups pass through ADC alignment; acquisition fails with the superseded capture helper | `bicep-peripherals/` |
| Bicep basic, corrected acquisition | PASS: initialization/arming, timing/register transport, ADC alignment, all eight columns and both rows, exact row mask; peripheral checks excluded | `bicep-acquisition/` |
| Bicep multiboard, peripheral scenario | INTERRUPTED: timing/register access, missing-rail/power-cycle/arming checks and telemetry/NACK recovery pass; connector and later checks incomplete | `multiboard-peripherals/` |
| Bicep multiboard, corrected acquisition | INTERRUPTED: timing/register access and initialization/arming pass; ADC calibration and acquisition incomplete | `multiboard-acquisition/` |

Evidence directories are relative to `build-evidence/systemsim-20261203/`.
Completed scenario results retain their manifest and scenario SHA-256. The
interrupted runs have explicit `partial-result.json` files derived from completed
PASS markers in their logs, plus shutdown records. Split runs do not establish
one uninterrupted full-scenario pass after all injected faults. All task-owned
remote runs have stopped and their evidence has been retrieved locally.

Next: run the full Bicep basic and multiboard scenarios with these fixes,
recording the chosen SURF revision explicitly. Complete multiboard connector,
fault recovery, both ADC alignments, readout routing and exact masking.

Rev1 equivalence to a pre-rename vendor baseline and affected production builds
remain unverified. The prior Rev1 settings were recorded from source; a
pre-rename vendor baseline has not been run.

A focused GHDL column-FEB fixture also exposes a time-zero overflow in the
unchanged `ColumnFebSaBiasAmp`: uninitialized real-valued signals enter its gain
equations. Resolve analog initialization before qualifying that fixture. The
style cleanup's settled-output comparison used identical zero-initialized
temporary model copies; it does not establish normal startup behavior.

This belongs to the [Bicep support workstream](README.md). Follow
[development and work tracking](../../WORKFLOW.md): the owning issue should
carry acceptance and revision-specific results when assigned. No issue has
been created by this implementation. The sequence below records the intended
architecture and qualification work, not a claim that every exit criterion passed.

## Scope and current implementation

[WarmTdmSystemSim](../../../firmware/simulations/WarmTdmSystemSim/tb/WarmTdmSystemSim.vhd)
now selects Rev1 or Bicep board assemblies from a generated configuration package.
The Bicep assemblies instantiate the physical production wrappers, external
clock crossing, rail/startup fixtures, converters and sensor models. The shared
manifest selects the Rogue tree and supplies the live identity check.

Retain the existing detector interfaces and useful peripheral models. Exercise
the production Bicep physical wrappers and their actual pin wiring. Preserve
register/data formats and normal hardware CLI operation. Initial Bicep coverage
is integer PID, 1G column coordinator, column followers and row followers,
matching the current development targets.

Full external timing-constraint completion is a separate shared engineering
task. Simulation can check modeled interface behavior and deliberate skew
scenarios; it does not establish PCB timing, electrical calibration or hardware
acceptance. Likewise, Rogue TCP transport does not establish physical Ethernet
performance even when its payload pacing represents 1G or 10G.

## Naming and hierarchy

Use family first for board-specific entities. Use `Sim` for an assembly of
production RTL and simulated surroundings, `Model` for external hardware, and
`Tb` for a self-checking HDL testbench.

| Existing entity or directory | Intended replacement |
|---|---|
| `GroupTb` / `firmware/simulations/GroupTb/` | `WarmTdmSystemSim` / `firmware/simulations/WarmTdmSystemSim/` |
| `ColumnFpgaBoardSim` and its `ColumnFpgaBoardModel` assembly | `Rev1ColumnBoardSim` |
| `RowFpgaBoardSim` and its `RowFpgaBoardModel` assembly | `Rev1RowBoardSim` |
| `ColumnReadoutFebModel` | `Rev1ColumnFebModel` |
| `RowFebModel` | `Rev1RowFebModel` |
| New Bicep assemblies | `BicepColumnBoardSim`, `BicepRowBoardSim` |
| New Bicep front ends | `BicepColumnFebModel`, `BicepRowFebModel` |

The existing `BoardModel` contains the DUT and carrier peripherals; `BoardSim`
adds the FEB. Consolidate this confusing assembly split while retaining separate
FEB models and reusable device/circuit models. Extract common carrier fixtures
only where they remove actual duplication. Keep genuinely shared models neutral
and name board-specific circuit/population choices explicitly.

```text
WarmTdmSystemSim
  Column board simulations
    Production FPGA top
    Carrier peripheral and power models
    Front-end model
  Row board simulations
    Production FPGA top
    Carrier peripheral and power models
    Front-end model
  Timing links and PGP ring
  Load-board or detector models
```

`BicepColumnBoardSim` must instantiate `BicepColumnBoard`;
`BicepRowBoardSim` must instantiate `BicepRowBoard`. Reusing the shared application
with only a changed `BOARD_TYPE_G` would omit physical-wrapper coverage. Model
the crossed Bicep timing pair outside the DUT, with production compensation
enabled. Derive connector wiring independently from schematic evidence rather
than importing the DUT's permutation table into the expected-output model.

Update active build scripts, waveform paths, power-analysis references,
co-simulation clients and documentation together. Retain archived evidence under
its original names. Do not rename the software `Group` abstraction or its tree
paths merely because the simulation top changes. Inventory single-board benches
and rename maintained ones by family/role and purpose; do not preserve a broken
or unused bench through a new compatibility wrapper.

## One configuration for HDL and software

### Source file and presets

Check YAML presets into
`firmware/simulations/WarmTdmSystemSim/configs/`. Start with `rev1-basic.yaml`,
`bicep-basic.yaml` and `bicep-multiboard.yaml`. The first Rev1 preset must record
the actual baseline settings established during migration.

Proposed Bicep basic configuration:

```yaml
schemaVersion: 1

boards:
  - name: Column0
    boardType: Bicep
    role: Column
    frontEnd: BicepColumnFeb
    coordinator: true

  - name: Row0
    boardType: Bicep
    role: Row
    frontEnd: BicepRowFeb

firmware:
  pid: Int
  ethernet: 1G
  rowAddrBits: 7

transport: PgpRing

load:
  profile: WAFER_32
  detectors: 1
  variationSeed: 0
```

Use the CLI's hardware vocabulary: `Rev1`, `Rev1AwaXe`, `Bicep`, and full
front-end class names such as `Rev1ColumnFeb` and `BicepRowFeb`. `Rev1AwaXe`
is accepted only when its actual simulation implementation is qualified.
Do not infer support for a profile from the existence of a Python class.

Board-list order defines ring order. Initially require the first entry to be
the sole column coordinator and require columns before rows, matching the
current host mapping. Permit only implemented board counts and profile
combinations. Support mixed board families later through an explicit extension,
not as an accidental consequence of the schema.

Firmware settings are uniform across the applicable boards in the initial
schema: PID applies to columns; Ethernet describes the coordinator; row address
width applies to row-indexed memories. Followers do not acquire hardware
Ethernet merely because the system has an Ethernet setting. Direct-access
simulation bridges are an explicit transport exception.

`BICEP3` remains a detector-load preset, independent of Bicep electronics. Load
topology must fit the available column channels and physical row-select lines.
Logical RAM depth, software `maxRows`, and the number of physical outputs remain
distinct. Default software `maxRows` to the elaborated depth; allow a smaller
runtime value within that bound.

### Resolution and generated artifacts

Proposed invocation from the simulation directory:

```bash
make vcs SIM_CONFIG=configs/bicep-basic.yaml
```

Add a small Python resolver with strict schema validation. Reject unknown keys,
unknown values, duplicate names, invalid coordinator placement, incompatible
board/front-end pairings, unsupported profiles and insufficient detector
resources. Do not silently fall back to Rev1 or accept misspelled booleans.

Resolve defaults once and generate into the build directory:

- `WarmTdmSystemSimConfigPkg.vhd`: normalized board selections, counts, firmware
  options, model settings and assigned bridge ports.
- `sim-manifest.json`: the same resolved configuration, board-to-ring/tree
  mapping, endpoint allocation, configuration digest, source/submodule revisions,
  working-tree identity and resolver/schema version.

Load the generated package before the system top. Include configuration and
generator identity in build invalidation; different configurations must not
reuse an incompatible elaborated executable. Keep generated files out of the
source tree. Finalize build/tool provenance after successful elaboration.

Assign TCP endpoints deterministically, allow an explicit allocation base for
concurrent runs, and reject collisions. Keep endpoint assignment in the manifest
rather than adding another hard-coded Python port table.

The resolver must not execute arbitrary YAML tags, import user-named classes or
treat configuration strings as shell/Tcl code. Use a finite supported-profile
registry mapping selections to HDL and Python implementations.

### Software launch and runtime identity

Add a simulation-launch path that consumes the generated manifest and selects
the existing board/front-end classes, PID path, row depth, transport and ports.
Keep ordinary hardware CLI use unchanged. When a manifest is supplied, reject
conflicting structural CLI overrides; permit runtime choices such as output
directory and software `maxRows` within the elaborated limit.

A JSON file alone does not prove which executable is running. Compile the
configuration digest into the simulator and expose it with the resolved identity
through a simulator-only control endpoint. The launcher must compare it before
initialization writes. Keep simulator identity/fault controls separate from
production register space and acquisition transport. Extend the existing
co-simulation result manifest with this live identity check and the compiled
configuration, preserving software-revision information separately.

### Runtime scenarios

| Setting or action | Configuration stage |
|---|---|
| Board family/front end, count, PID and RAM depth | Elaboration |
| PGP ring versus direct access, detector topology, nominal model parameters | Elaboration/startup |
| Power cycles, individual rail faults, timing interruptions, sensor readings, acquisition | Runtime test scenario |

Use the simulator-only controls for deterministic fault injection and model
observations. Record actions against simulation time. Keep scenarios in Python
tests or scenario data consumed by those tests; do not create another build
preset for every fault sequence. Tests must configure and operate the DUT over
normal Rogue/SRP paths rather than force its internal state.

## Model coverage

| Area | Required behavior |
|---|---|
| Carrier power | Rail-good responses to enable/reset, modeled settling, controllable missing/dropped rails, startup inhibits and repeatable recovery |
| Timing wiring | Real receiver/serializer path, external pair inversion, clock interruption and reset/relock behavior |
| Row outputs | All four DAC banks, physical RS0-31 wiring, front-end scaling, sleep/reset behavior and output inhibition |
| Column fast DACs and ADC | Actual bank/channel wiring, converter models, nominal front-end gains, ADC patterns/alignment and acquisition |
| Column slow/TES DACs | Two AD5679 devices with external references and the Bicep channel allocation; eight AD5542 devices, LDAC and relay behavior |
| Monitoring | PAC1954/TMP451 transaction behavior used by the drivers, refresh/snapshots, register widths/byte order, alerts and error responses; existing shared devices as needed |
| Communication | Coordinator/follower routing, direct-access mode, real simulated PGP ring and recovery, explicit host-transport limitations |

Reuse working device models after checking their reset, reference, select and
load semantics. A RAM-backed I2C responder may establish addressability but is
insufficient for refresh-dependent telemetry tests. Reuse or adapt existing
behavioral fixtures where practical; keep expected results independent of DUT
lookup tables and Python conversion functions.

Analog models are nominal functional models. Include the output enables and
power dependencies needed to observe inhibited versus active outputs. Do not
claim physical settling, calibrated gains, reference contention before FPGA
configuration, or transistor-level behavior from those models.

## Implementation sequence

### 1. Establish and rename the Rev1 baseline

Inventory the maintained simulation tops, models, launchers, generated paths
and waveform scripts. Record a reproducible Rev1 run before changing hierarchy.
Resolve the current Tcl/entity/comment disagreements explicitly: the Tcl loader
currently selects integer PID, direct access and zero variation, while comments
or entity defaults describe other choices; its `USE_FLOAT_PID` handler never
selects true. Preserve the recorded baseline in a preset and test both intended
PID choices rather than silently changing defaults during the rename.

Rename the system top/directory, consolidate board assemblies and name the
Rev1 FEB models. Repair copied headers in touched files. Update references and
demonstrate the same Rev1 register, timing and readout behavior under the new
names. Keep existing integer/FP and transport coverage identifiable.

### 2. Implement configuration generation and software consumption

Implement the schema, supported-profile registry, deterministic generated
package, manifest, endpoint allocation and build invalidation. Wire Ruckus to
the generated configuration instead of accumulating independent environment
overrides. Support the named presets and an explicit custom file without a
configuration inheritance framework.

Implement the manifest-based software launch and simulator identity endpoint.
Test invalid configurations, reproducible output, changed-config rebuilds,
concurrent endpoint allocation and refusal to connect with a mismatched digest.
Ensure both generated settings and actual elaborated settings agree.

### 3. Add Bicep board assemblies and normal startup

Add simulation transport-port passthrough generics to the physical wrappers,
preserving synthesis defaults and physical ports. Instantiate those wrappers in
the new board simulations and connect reference clocks, crossbar/timing wiring,
power models and converters. Adapt existing reusable models and add Bicep FEB
models from the established schematic traces.

Bring up one column coordinator and one row follower, then a second column.
Verify identity, controlled power-on, complete DAC initialization, explicit
output enable, all physical channel mappings, ADC alignment and finite readout.
Keep direct-access success distinct from PGP-ring success.

### 4. Add telemetry behavior and fault scenarios

Integrate sensor models and simulation controls for sensor values, rail faults
and timing interruption. Check missing rails, initialization timeout, power
cycling, readiness loss/output inhibition and deliberate recovery. Verify
monitor snapshots and transport errors through the production Rogue drivers.
Do not infer automatic timing recovery where only explicit reset/relock has
been established.

### 5. Qualify system regressions and document operation

Run the supported Rev1 baseline and Bicep basic/multiboard configurations through
the existing co-simulation client framework. Exercise controls, all row/column
outputs, acquisition, masks, selected detector response and PGP recovery. Adapt
Rev1-specific startup assumptions in clients rather than disabling Bicep's
startup policy. Include failure assertions and model observations, not only
successful register readback.

Use focused GHDL/cocotb tests for reusable digital behavior, and the repository's
VCS/vendor simulation flow for the complete system and primitives. Use the documented Vivado 2025.1/VCS X-2025.06 flow for system simulation
(the existing floating-point IP simulation workaround), and Vivado 2024.1 for
affected physical-target builds. Check production-wrapper
generic changes against representative Rev1 and all three Bicep targets. Record
compile/elaboration logs, runtime assertions, model/source revisions,
configuration digest, host mode, scenario seeds and acquisition artifacts.

Move stable usage instructions into the firmware/software guides, simulation
README and `software/cosim/README_cosim.md`. Retire obsolete GroupTb instructions
after repairing their active references. Leave hardware acceptance on the Bicep
workstream; successful co-simulation does not complete it.

## Completion criteria

The implementation is ready for review when the supported presets reproducibly
build, the launcher constructs the matching tree from verified simulator identity,
and Rev1 plus Bicep basic/multiboard regressions demonstrate the specified
startup, telemetry, mapping, readout and recovery behavior. Unsupported
combinations must fail clearly. The normal workflow must not require editing
HDL or repeating structural settings on the software command line.

AwaXe/LnTes simulation variants, mixed carrier rings, Bicep FP/10G profiles and
additional coordinator placements are explicit extensions after their model
and target combinations are qualified. The configuration format must not imply
those combinations work before that evidence exists.
