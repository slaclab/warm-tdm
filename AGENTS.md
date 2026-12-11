# Warm TDM — Agent Orientation

## Project Summary

Warm TDM is a time-division multiplexing detector readout system for TES (Transition-Edge Sensor) bolometric detector arrays using SQUID multiplexing, developed at SLAC National Accelerator Laboratory.

The system has two board types:
- **Row boards** — Drive row-select DAC signals for TDM switching (sequentially addressing detector rows)
- **Column boards** — Digitize SQUID amplifier signals via ADC, apply real-time DSP (PID loops, filtering, flux-jump detection), and drive bias/feedback DACs

Boards communicate via a **PGP ring topology** with Ethernet bridge for host access, and synchronize via a **custom serialized timing protocol** (259-bit frames, 8B/10B encoded). A "**Group**" is a set of Row + Column boards managed as a single unit (typically 2 Row + 4 Column boards).

## Repository Layout

```
warm-tdm/
├── firmware/
│   ├── build/ -> (symlink)     # Vivado build outputs (symlink to local scratch)
│   ├── targets/                # Current Row/Column board configurations
│   │   ├── Rev1K325ColumnInt/ # Kintex-7, integer PID, prom output
│   │   ├── Rev1K325ColumnFp/  # Kintex-7, floating-point PI, prom output
│   │   ├── Rev1K160Row/    #   Kintex-7, prom output
│   │   ├── Makefile            #   Aggregate release build
│   │   └── ...                 #   Part/front-end/coordinator/Ethernet variants
│   ├── common/warm_tdm/        # Shared RTL library
│   │   ├── rtl/                #   Production logic and shared packages
│   │   ├── sim/                #   Device simulation models
│   │   ├── xdc/                #   Shared timing constraints
│   │   ├── ip/                 #   Xilinx IP cores (Int2Fp, FpMac)
│   │   └── ruckus.tcl          #   Loads common sources into build
│   ├── python/warm_tdm/        # PyRogue device drivers (~47 files)
│   ├── simulations/            # WarmTdmSystemSim, AdcDspFpTb, WaferModelTb
│   ├── submodules/             # surf + ruckus (git submodules)
│   └── releases.yaml           # Release and packaging config
├── software/
│   ├── python/warm_tdm_api/    # High-level API (tuning, data, GUI logic)
│   │   ├── widgets/            #   PyDM UI components
│   │   └── operations/         #   Client-side operational layer (acquisition,
│   │                           #   setup, analysis); import explicitly
│   ├── scripts/                # Executable entry points (server, GUI, client);
│   ├── hwtest/                 # Physical-bench checks and reproducers
│   ├── cosim/                  # WarmTdmSystemSim/VCS cosim checks (VirtualClient) +
│   │                           #   PID-lock driver; see README_cosim.md
│   ├── examples/cpp_extension/ # Unmaintained native-extension reference
│   ├── notebooks/              # Output-free hardware/cosim/diagnostic templates
│   └── tests/                  # Unit tests and explicit Rogue smoke checks
├── docs/
│   ├── RELEASE.md              # Release process + git workflow
│   └── src/                    # Sphinx documentation source
├── conda.yml                   # Conda environment definition
├── .gitmodules                 # Submodule declarations (surf, ruckus)
└── releases.yaml               # Top-level release config
```

## Architecture Overview

### Data Flow (Column Board)

```
AD9681 ADC → DataPath → AdcDsp (PID + baseline + flux-jump) → EventBuilder → PGP Stream → Host
                                    ↕
                          FastDacDriver (SQ1 feedback)
                          RowDacDriver (SA feedback)
```

### Timing System

A dedicated serialized link distributes synchronization across all boards:
- 259-bit timing frame (`TIMING_NUM_BITS_C`) with 8B/10B encoding
- K-character framing: IDLE, START_RUN, ROW_STROBE, SAMPLE_START/END, PWR_SYNC_WAIT, etc.
- `LocalTimingType` record decodes timing into: runTime, rowStrobe, sample, rowSeq, daqReadout signals
- Coordinator board (RING_ADDR_0) generates timing; other boards receive and decode
- See `firmware/common/warm_tdm/rtl/TimingPkg.vhd` for all protocol constants
- For the full protocol specification (control characters, row-boundary sequences, pwrSync behavior), see [`firmware/common/TimingProtocol.md`](firmware/common/TimingProtocol.md)

### Communication

- **PGP ring**: Boards connected in a ring via MGT links; `RingRouter` routes frames by address and tags each board's data with its ring address in `tDest[6:4]` (stream type in `tDest[3:0]`)
- **Ethernet bridge**: Coordinator board bridges Ethernet↔PGP ring for host access
- **Host protocol**: RSSI/SRP over UDP (register access on port 8192, data on port 8193)
- **Data channelization**: the full TDEST scheme — per-board stream tags, the ring board tag, host demux, file-channel layout (readout=9, PID-debug=0–7, config=255), the multi-board caveat, and the migration plan — is documented in [`firmware/common/DataChannelization.md`](firmware/common/DataChannelization.md)

### Platform Support

| Platform | Part | Transceiver | Targets |
|----------|------|-------------|---------|
| Kintex-7 | XC7K160T / XC7K325T | GTX/GTP | Rev1K160*, Rev1K325*, BicepK325* |
| Artix UltraScale+ | xcau25p | GTY | ColumnAu25p |

Platform-specific files use suffixes: `*7s.vhd` (7-Series), `*Usp.vhd` (UltraScale+)

### Clock Domains

- **125 MHz** — AXI-Lite bus (`axilClk`), derived from 250 MHz GT ref via MMCM
- **250 MHz** — GT reference clock (`gtRefClk0`)
- **156.25 MHz** — Secondary GT reference for Ethernet (`gtRefClk1`)
- **Variable** — Timing clocks (timingRxClk, timingTxClk) and ADC clocks (500 MHz data clock on Column)

## Key Entities

| Entity | Path (under `firmware/common/warm_tdm/rtl/`) | Role |
|--------|----------------------------------------------|------|
| WarmTdmCore | `WarmTdmCore.vhd` | Top integration: timing + comms + AXI crossbar + app |
| DataPath | `DataPath.vhd` | ADC interface + DSP pipeline instantiation |
| AdcDsp | `AdcDsp.vhd` | Per-column PID loop, baseline tracking, flux-jump |
| Timing | `Timing.vhd` | Top timing module (instantiates Tx + Rx) |
| TimingTx | `TimingTx.vhd` | Timing frame generation (coordinator only) |
| TimingRx | `TimingRx.vhd` | Timing frame receive and decode |
| TimingPkg | `TimingPkg.vhd` | Protocol constants and LocalTimingType record |
| PgpEthCore | `PgpEthCore.vhd` | PGP ring + Ethernet bridge |
| RingRouter | `RingRouter.vhd` | Frame routing/depacketization in PGP ring |
| EventBuilder | `EventBuilder.vhd` | Packs 8-channel DSP output into data frames |
| RowDacDriver | `RowDacDriver.vhd` | Row-select DAC sequencing |
| FastDacDriver | `FastDacDriver.vhd` | SQ1 feedback fast DAC driver |
| WarmTdmPkg | `WarmTdmPkg.vhd` | Package constants and AXI stream configs |

## Firmware Conventions

Follow [SURF's VHDL conventions](firmware/submodules/surf/docs/vhdl-conventions.md)
for new and substantially reworked project VHDL, including RTL, simulation
models, wrappers and testbenches. This includes the state-record `comb`/`seq`
pattern where applicable, interface timing, readable statement layout and
annotated port maps. Preserve established interfaces and avoid restyling
unrelated code. Check edited VHDL with
`vsg -c firmware/submodules/surf/vsg-linter.yml -f <files>`; the written
conventions also apply where lint rules are disabled.

- **Library**: All RTL loaded as `-lib warm_tdm`
- **VHDL standard**: 2008 (`-fileType "VHDL 2008"`)
- **Naming**: Entity names match filenames (`AdcDsp` → `AdcDsp.vhd`)
- **Generics**: Suffixed `_G` (e.g., `TPD_G`, `SIMULATION_G`, `RING_ADDR_0_G`, `ETH_10G_G`, `GEN_ADC_FILTER_G`)
- **Constants**: Suffixed `_C` (e.g., `AXIL_CLK_FREQ_C`, `APP_BASE_ADDR_C`)
- **Signal style**: camelCase (`axilClk`, `timingRxData`)
- **Architecture**: Always named `rtl`
- **SURF library usage**: Import `surf.StdRtlPkg`, `surf.AxiLitePkg`, `surf.AxiStreamPkg`, `surf.SsiPkg`
- **XDC split**: Common timing constraints AND board pinouts live in `common/warm_tdm/xdc/`; each target loads its own pinout by explicit `loadConstraints -path` (the common `xdc` `-dir` auto-load stays disabled so a target pulls in only its own pinout)
- **Platform abstraction**: Wrapper entities instantiate `*7s` or `*Usp` variants based on `FPGA_FAMILY_G` or target context
- **License**: SLAC proprietary header required on all source files

For detailed firmware conventions, see [`firmware/FIRMWARE_GUIDE.md`](firmware/FIRMWARE_GUIDE.md).

## Software Conventions

- **Two Python packages**:
  - `warm_tdm` (in `firmware/python/`) — Low-level PyRogue device drivers mapping FPGA registers
  - `warm_tdm_api` (in `software/python/`) — High-level control, tuning algorithms, GUI logic
- **`warm_tdm_api.operations` subpackage**: client-side operational layer
  (acquisition, hardware setup, analysis/plotting) driving the rogue tree
  remotely; kept distinct from the tree device modules. Not auto-imported — use
  `import warm_tdm_api.operations`. Hardware-coupled ops are methods on a
  `Session` object (`ops.connect()`/`ops.use()` establish a cached default for
  the notebook shims; tests/scripts construct their own `Session`). Pure helpers
  live in `formats.py`. (Formerly the `warm_tdm_jupyter` package.)
- **Device file naming**: Underscore prefix (`_AdcDsp.py`), exported via `__init__.py`
- **Device pattern**: Classes inherit `pr.Device`, registers defined as `pr.RemoteVariable(offset=..., bitSize=..., bitOffset=...)`
- **Commands**: `@self.command()` for software commands; `pr.RemoteCommand` with function callbacks for register-backed commands
- **Hierarchy**: `GroupRoot` → `Group` → `HardwareGroup` → board devices → sub-devices
- **Tuning**: Long-running algorithms implemented as `pr.Process` devices (start/stop/status)
- **GUI**: PyDM-based widgets in `software/python/warm_tdm_api/widgets/`
- **Client-server**: ZMQ-based PyRogue server; clients connect remotely

Copy notebooks with `software/scripts/new_run.py` into external measurement
directories (or ignored root `runs/`). Use `ops.connect(run_dir=...)` to reconnect
to the same data/config directories. Executed notebooks and captures stay outside
Git; see [`docs/notebook-runs.md`](docs/notebook-runs.md). Historical notebook
outputs are preserved under `docs/reference/measurements/`.

For detailed software conventions, see [`software/SOFTWARE_GUIDE.md`](software/SOFTWARE_GUIDE.md).

### PyRogue Coding Style

Apply these rules to new and substantially reworked PyRogue device/tree code in
both `firmware/python/warm_tdm` and `software/python/warm_tdm_api`. Operations,
analysis, tests and GUI helpers retain their surrounding Python conventions.
Preserve existing public names and constructor arguments, and avoid unrelated
restyling. Existing files contain variations; use the rules below for new code.

- **Explicit tree declarations**: Prefer direct
  `self.add(pr.RemoteVariable(...))`, `self.add(pr.LinkVariable(...))` and
  `self.add(SomeDevice(...))` declarations. Use loops for repeated channels.
  Helpers should encapsulate meaningful shared behavior while keeping the
  resulting tree easy to understand.
- **Declaration formatting**: Put one keyword argument per line for variables,
  commands and child devices. Use spaces around `=` and align the `=` signs
  within each declaration block. Use single-quoted strings by default. Close
  the declaration with `))` on the final argument line.
- **Whitespace and readability**: Always put a blank line between Variable
  declarations, including RemoteVariable, LocalVariable and LinkVariable.
  Also separate command and child-device declarations with blank lines. Be
  liberal with blank lines throughout device code: separate logical steps,
  callback definitions and their declarations, and groups of related nodes.
  Favor readable spacing over compact blocks of code.
- **Naming**: Use PascalCase for classes and tree node names, such as
  `BoardMonitor`, `SnapshotValid` and `ReadMeasurements`. Use lowerCamelCase
  for new device methods, callbacks and internal state, with a leading
  underscore for private implementation details, such as `_addMeasurement`
  and `_readLock`. Preserve names required by Rogue overrides and existing APIs.
- **Callbacks**: Keep callbacks close to the declarations that use them.
  Small callbacks used by one variable can be nested functions in `__init__`.
  Use lambdas for simple expressions or forwarding, named functions for
  multi-step logic, and methods when behavior is shared or substantial.
  Explicitly bind loop indices in callbacks to avoid late-binding errors.
- **Tree access and commands**: Prefer attribute and indexed tree access when
  names are known (`self.Temperatures`, `self.Rails[index]`); use `nodes[name]`
  for dynamic lookup. Define software commands with `@self.command()` and
  register-backed commands with `pr.RemoteCommand`. Introduce a separate
  method behind a software command only for a concrete reason, such as reuse.
- **Linked variables**: Declare dependencies for derived values and propagate
  `read`, `write` and `index` as appropriate. Make deliberate cached-value
  access apparent in the code. Keep units, display formatting, descriptions
  and configuration groups with the declaration.

Example declaration layout:

```python
self.add(pr.LocalVariable(
    name        = 'SnapshotValid',
    description = 'True after a complete successful ReadMeasurements; '
                  'false during a read or after failure.',
    value       = False,
    mode        = 'RO',
    groups      = ['NoConfig']))

self.add(pr.LocalVariable(
    name        = 'LastUpdate',
    description = 'UTC completion time of the last successful snapshot.',
    value       = '',
    mode        = 'RO',
    groups      = ['NoConfig']))
```

## Build System

Uses SLAC **ruckus** build system wrapping Xilinx Vivado.

### Vivado version (important)

Firmware builds **must use Vivado 2024.1**. Later versions have a bug that
causes hold-time errors in timing closure. Vivado is not on PATH by default;
source it before building:

```bash
source /sdf/group/faders/tools/xilinx/2024.1/Vivado/2024.1/settings64.sh
```

### Target Makefile Pattern
```makefile
target: prom                    # 'prom' for 7-series, 'bit' for AU25P
export PRJ_PART = XC7K160TFFG676-1
export RUCKUS_DIR = $(abspath $(PWD)/../../submodules/ruckus)
export PRJ_VERSION = 0x00000001
export GIT_BYPASS = 1
export GZIP_BUILD_IMAGE = 1
include $(RUCKUS_DIR)/system_vivado.mk
```

### Target ruckus.tcl Pattern
```tcl
source -quiet $::env(RUCKUS_DIR)/vivado_proc.tcl
loadRuckusTcl $::env(TOP_DIR)/submodules/surf
loadRuckusTcl $::env(TOP_DIR)/common/warm_tdm
loadSource -lib warm_tdm -dir "$::DIR_PATH/rtl" -fileType "VHDL 2008"
loadConstraints -path $::env(TOP_DIR)/common/warm_tdm/xdc/WarmTdmCore.xdc
loadConstraints -dir "$::DIR_PATH/xdc"
# Feature generics set via:
set_property generic "RING_ADDR_0_G=true ETH_10G_G=true" [current_fileset]
```

### Build Commands
```bash
# Single target
cd firmware/targets/Rev1K325ColumnInt1G && make prom

# All targets
cd firmware/targets && make

# Specific target via aggregate Makefile
cd firmware/targets && make ColumnAu25p

# Open Vivado GUI for a target
cd firmware/targets/Rev1K325ColumnInt1G && make gui
```

### Build Output Location

**IMPORTANT**: `firmware/build/` is a symlink (typically to a local scratch disk). It will NOT appear in `find` searches unless you follow symlinks. Always check this path directly — do not search the filesystem for build outputs.

```bash
# List available build targets
ls firmware/build/

# Typical structure for a target
firmware/build/<TargetName>/
├── <TargetName>_project.xpr         # Vivado project file
├── <TargetName>_project.runs/
│   ├── synth_1/runme.log            # Synthesis log (check for ERRORs here)
│   ├── impl_1/runme.log             # Implementation log
│   └── <IpName>_synth_1/runme.log   # Per-IP synthesis logs
├── <TargetName>_project.cache/
├── <TargetName>_project.gen/
└── <TargetName>_project.srcs/
```

Final images (`.bit`, `.mcs`) go to:
```
firmware/targets/<TargetName>/images/
```

To diagnose a failed build:
```bash
# Check synthesis log for errors
grep "ERROR" firmware/build/<TargetName>/<TargetName>_project.runs/synth_1/runme.log

# Check implementation log
grep "ERROR" firmware/build/<TargetName>/<TargetName>_project.runs/impl_1/runme.log

# List all available build outputs
ls firmware/build/
```

## Running the Software

```bash
# Create conda environment
conda env create -f conda.yml

# Start hardware server (headless)
cd software/scripts && python warmTdmServer.py --ip <board-ip>

# Start with GUI
python warmTdmServer.py --gui --ip <board-ip>

# Command-line client
python warmTdmClientCmd.py

# Emulation mode (no hardware — fakes register memory via MemEmulate)
python warmTdmGui.py --emulate       # or warmTdmServer.py --emulate (headless)
```

## Releases

Feature and ordinary fix PRs target **`pre-release`**, explicitly using
`gh pr create --base pre-release`. Reviewed work may integrate before hardware
acceptance, provided the appropriate checks pass and remaining acceptance is
recorded on an open issue. **Merge, do not rebase** when updating branches.

Only release promotion PRs target **`main`**. Promote a verified candidate from
`pre-release` or a temporary `release/<version>` branch; temporary release
branches accept stabilization-fix PRs as the documented exception. Fixes must
also reach `pre-release`. Releases are cut by tagging `main` with `vX.Y.Z`.
Pushing a version tag triggers the `gen_release` CI job, and firmware `.mcs`
images are attached via `ruckus/scripts/firmwareRelease.py`.

For the full workflow, versioning scheme, and release steps, see
[`docs/RELEASE.md`](docs/RELEASE.md). Release packaging config is in
[`firmware/releases.yaml`](firmware/releases.yaml).

## Project Board & Issue Tracking

The canonical policy is [Development and work tracking](docs/WORKFLOW.md).
Use it when creating/updating issues, PRs, project items or verification docs.

- **Issues own unfinished work.** Keep the original feature issue open through
  hardware acceptance. Store acceptance checklists in its body and candidate-
  specific test results in comments. A merged PR does not complete acceptance.
- **PRs own implementation review.** Record validation at that revision and
  link to the issue for remaining work. Use `Refs #<n>` while acceptance
  remains; avoid premature closing keywords in descriptions and commits.
- **The [Warm-TDM Roadmap board](https://github.com/orgs/slaclab/projects/43)
  organizes those issues.** Set Priority, Track and Status in project fields.
  Do not duplicate statuses in bodies or add PRs as duplicate planning cards.
  Needs HW Test means ready for bench checks; In Progress includes active
  testing and fixes. Close accepted issues and let the board reflect closure.
- **`hw-verification` identifies the issue owning hardware checks.** The full
  queue is `repo:slaclab/warm-tdm is:issue is:open label:hw-verification`.
  Retain the label after closure. Separate verification sub-issues are reserved
  for independently managed checks; do not duplicate a parent's checklist.
- **Wiki/docs own reusable guidance.** The Hardware Verification wiki links
  to the live queue and procedures. Keep per-feature outcomes on issues and
  preserve old wiki links/history during migration. The Branch Merge Roadmap
  wiki explains sequencing decisions, linking to live work records.
- **`roadmap` marks epic/planning issues.** Link their actionable work rather
  than copying child progress. Do not mark deferred or canceled tests as passed.

The workflow document includes the migration sequence for existing issues,
wiki pages and board configuration. Updating repository docs alone does not
perform that migration.

## Essential Reading by Task

| Task Area | Start With These Files |
|-----------|----------------------|
| Timing protocol | [`TimingProtocol.md`](firmware/common/TimingProtocol.md), `TimingPkg.vhd`, `TimingTx.vhd`, `TimingRx.vhd`, `TimingSerializer*.vhd`, `TimingDeserializer*.vhd` |
| DSP / data path | `DataPath.vhd`, `AdcDsp.vhd`, `BiquadFilter.vhd`, `EventBuilder.vhd` |
| Communication / PGP | `PgpEthCore.vhd`, `RingRouter.vhd`, `PgpRingRouter.vhd`, `EthCore.vhd` |
| Row board firmware | `RowBoard.vhd`, `RowDacDriver.vhd` |
| Clock distribution | `ClockDist.vhd`, `TimingRx.vhd`, `TimingTx.vhd` |
| Adding a new target | Copy existing target dir; modify `Makefile` (PRJ_PART, target) and `ruckus.tcl` (generics, constraints) |
| PyRogue drivers | `_WarmTdmCore.py`, `_AdcDsp.py`, `_HardwareGroup.py`, `_TimingTx.py`, `_TimingRx.py` |
| Tuning algorithms | `software/python/warm_tdm_api/_SaTune.py`, `_Sq1Tune.py`, `_FasTune.py` |
| Simulation | `firmware/simulations/WarmTdmSystemSim/` (current boards), `firmware/simulations/AdcDspFpTb/`, `firmware/simulations/WaferModelTb/`, `firmware/common/warm_tdm/sim/` (device models) |
| Constraints / timing closure | `common/warm_tdm/xdc/WarmTdmCore.xdc` (shared), target-specific `xdc/` dirs |

## Task Plans

Update an existing workstream note only when unfinished work needs a handoff.
Do not create a document for each session, review, merge-readiness check, or
issue audit. Routine completed work needs no plan file. Put implementation
results on PRs, acceptance evidence and remaining checks on their owning
issues, and lasting explanations in the nearest guide or design document.

For a new substantial workstream that needs a handoff, use one concise
`docs/plans/<task-name>/README.md` with its goal, current state, important
decisions, affected modules, evidence links and next step. Update that note
instead of appending chronological reports or creating parallel PLAN,
PROGRESS and REVIEW files. Remove resolved hypotheses from the current
account; Git history and issue comments preserve their context. Keep logs,
generated output and build artifacts out of `docs/plans`.

Start with the [plans index](docs/plans/README.md), which maps each workstream
to its design records and owning issue. The `channelization` branch carries
multiple efforts; the frame-format, integer/FP PID, resource integration and
verification work have separate entry points. PID analysis and RSSI tuning are
separate proposals. Use live issue checklists for unfinished acceptance.

Document implemented interfaces and design decisions in permanent guides even
while their integration PR is open; identify the branch/compatibility boundary.
Use `docs/reference/` for intentionally dated analyses or recovered evidence.
Keep `docs/plans/` for active proposals, unresolved investigations and short
redirects needed by existing issue/wiki links. Before deleting a handoff,
preserve material test evidence and remaining obligations on its issue/PR and
repair incoming links. One-off code reviews, source inspections and cleanup
recaps need no replacement document; Git history is enough. Untracked notes
have no Git history: migrate their unique content before deleting them.
Integration does not make outstanding checks pass.

## Submodules

| Submodule | URL | Purpose |
|-----------|-----|---------|
| surf | github.com/slaclab/surf | SLAC Universal RTL Framework — AXI, protocols, device IP |
| ruckus | github.com/slaclab/ruckus | Build system — Vivado TCL automation, Makefile targets |

```bash
git submodule update --init --recursive
```
