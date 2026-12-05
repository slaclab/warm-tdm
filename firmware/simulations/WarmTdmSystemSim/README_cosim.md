# WarmTdmSystemSim

`WarmTdmSystemSim` replaces `GroupTb`. The system top contains board assemblies,
timing/PGP links and detector or resistive loads. Each `*BoardSim` contains its
production FPGA top, carrier devices and a separate `*FebModel`. The Bicep
assemblies instantiate `BicepColumnBoard` and `BicepRowBoard`, including their
physical wrappers and external timing-clock pair crossing.

## Configuration and build

Choose one YAML file. HDL and software consume its resolved configuration;
there are no independent structural top-level generic overrides.

| Preset | Electronics | Columns + rows | PID / Ethernet | Transport |
|---|---|---|---|---|
| `configs/rev1-basic.yaml` | Rev1 | 1 + 1 | Int / 10G | Direct |
| `configs/bicep-basic.yaml` | Bicep | 1 + 1 | Int / 1G | PgpRing |
| `configs/bicep-multiboard.yaml` | Bicep | 2 + 1 | Int / 1G | PgpRing |

The Rev1 preset preserves the former Tcl-selected configuration: integer PID,
direct access, zero wafer variation, seven row-address bits. These are distinct
from the old entity defaults and comments. Rev1 also accepts `pid: Fp` and
`ethernet: 1G` in a custom configuration. Bicep currently accepts Int/1G/7-bit
profiles only. Mixed families, AwaXe/LnTes models, other coordinator placements
and multiple row boards are rejected.

Board list order defines ring order and the manifest's tree mapping. One to
three columns must precede one row; only the first column is coordinator.
Load profiles are `WAFER`/`WAFER_32`, `WAFER_8X10`, `BICEP3`, `NIST_50R`, `BA4`
and `LOAD_BOARD`. `BICEP3` describes a detector, independently of the electronics.
Physical select-line use and packed logical row addresses are checked against
32 outputs and the configured RAM depth. Two detectors are allowed only when
their row/chip-select lines fit. Available column channels may model a subset
of a detector's physical columns, as in the existing detector harness.

```bash
# Existing simulation toolchain (FP IP requires 2025.1).
# Hardware bitfile builds still use Vivado 2024.1.
source /sdf/group/faders/tools/xilinx/2025.1/Vivado/2025.1/settings64.sh
source /sdf/group/faders/tools/synopsys/vcs/X-2025.06/settings.sh
cd firmware/simulations/WarmTdmSystemSim
make vcs SIM_CONFIG=configs/bicep-basic.yaml
```

Python 3 with PyYAML is needed during Makefile evaluation; override
`SIM_PYTHON` if necessary. The resolver rejects unknown keys, invalid pairings,
non-boolean coordinator values, unsupported profiles and inadequate resources.
The old `LOAD`, `USE_FLOAT_PID`, `ETH_10G`, `SIM_PGP_RING`, `VARIATION_SEED` and
`TES_CURRENT_SCALE` environment overrides are rejected. Edit a configuration
file instead. The supported TES coupling scale is the nominal value, 1.0.

The build directory is `firmware/build/WarmTdmSystemSim-<buildDigest>/`. It holds
`WarmTdmSystemSimConfigPkg.vhd` and `sim-manifest.json`. The digest covers the
resolved configuration, resolver version, tracked source state, new source files
and submodule state. A different identity gets a different project directory.
Generated files are not source files. The resolver preserves unchanged files'
mtimes. Configuration can be checked without Vivado:

```bash
# From the repository root
PYTHONPATH=software/python python -m warm_tdm_sim.config \
  firmware/simulations/WarmTdmSystemSim/configs/bicep-basic.yaml \
  --out /tmp/bicep-sim-config
```

After export, compile/elaborate and record actual tool/executable provenance:

```bash
# From the repository root; select the manifest printed/created by the build.
export SIM_MANIFEST="/absolute/path/to/firmware/build/WarmTdmSystemSim-<digest>/sim-manifest.json"
PYTHONPATH=software/python python -m warm_tdm_sim.elaborate --manifest "$SIM_MANIFEST"
# The command prints the simv path. In that executable's directory:
source setup_env.sh
./simv -licqueue -l simulate.log
```

`elaborate` records versions, log hash and executable hash only after successful
VCS completion, and rejects source changes since export. Keep `elaboration.log`,
`simulate.log`, the manifest and scenario results together. An exported project
or a successful GHDL interface check is not a successful vendor elaboration.

## Host connection

In another shell with the project's Rogue environment:

```bash
cd software/scripts
python warmTdmServer.py --simManifest "$SIM_MANIFEST"
```

This selects board/FEB classes, counts, PID, RAM depth, transport and endpoints.
Structural CLI options cannot accompany `--simManifest`. Runtime choices such
as `--maxRows 32`, GUI and diagnostic options remain available; `maxRows` defaults
to the elaborated depth and cannot exceed it. Ordinary hardware CLI use is
unchanged. The server reads the separate simulator control endpoint and compares
the compiled digest before starting its production device tree. A mismatched or
unreachable simulator prevents startup. The verified digest and manifest are
exposed as `SimulationBuildDigest` and `SimulationManifest` for existing cosim
clients to record alongside their own software revision.

`PgpRing` instantiates the real simulated GTX/PGP path; followers have no Ethernet
bridge. `Direct` retains the historical per-board register bridges and omits
GTX transport. **Direct mode qualifies coordinator acquisition only**: follower
acquisition still uses PGP in the production design. Use `PgpRing` for multiboard
acquisition and routing/recovery tests. The reserved nonzero PGP port numbers in
Direct mode are selectors; the old TCP PGP link implementation is disabled.

Endpoints are assigned from `portBase` (default 10000). SRP/data use port pairs;
per-board bridge banks are spaced by 128, data starts at base+1024, and control
at base+4096. The manifest contains actual host ports and HDL bridge bases.
Use widely separated allocation bases (for example 10000 and 20000) and
independent source/build workspaces for concurrent runs. Host bridges are on
localhost. Hardware RSSI behavior and
physical Ethernet PHY behavior are not covered by the TCP bridges.

## Scenarios and model observations

The standalone scenario owns its Rogue tree; do not run the server simultaneously:

```bash
python software/cosim/verify_system_sim.py --manifest "$SIM_MANIFEST" \
  --output /tmp/bicep-basic-result --timeout 600 --acquire-seconds 30
```

It verifies live identity, register/timing access, Bicep power qualification and
explicit arming, telemetry and NACK recovery, row/column/slow/TES connector
mapping, relay and offset behavior, rail loss, timing interruption/relock, PGP
recovery, selected SSA response/channel isolation, ADC calibration, readout and exact masks. It retains `system-result.json`, the
compiled configuration, scenario SHA-256, timestamped fault actions and acquisition files. A
failed assertion is a failed result, including cleanup failures. Runtime waits
use simulation ticks where possible; transaction/acquisition timeouts are wall
time. Existing `verify_cosim_readout.py`, controls/tuning/PID clients remain
available for their more specialized checks. The integer/FP PID suite now
resolves YAML configurations and launches from generated manifests.

Bicep telemetry sweeps and ADC alignment can each take many minutes of wall
time. `--timeout` applies to individual waits, not the complete scenario.
The ADC alignment process exposes `Progress`, `Message` and `Outcome` for
monitoring. Readout uses enabled DSPs with zero feedback gains and keeps the
writer open after stopping timing until the final Ethernet batch drains.

The separate `SystemSimControl` AXI memory service is simulation-only:

| Address | Access | Meaning |
|---|---|---|
| `0x000..0x01c` | RO | 256-bit build digest, little-endian words |
| `0x020` | RO | 64-bit 10-ns tick count |
| `0x028` | RO | Number of boards |
| `0x100 + 16*b` | RW | Board stimulus word |
| `0x104 + 16*b` | RO | Rail-good bits 0–10; analog enable bit 11; DAC sleep bit 12; ADC powerdown bit 13 |
| `0x1000 + 256*b` | RO | 64 signed 32-bit model observations |

Stimulus bits 0–10 force individual rails bad, bit 11 interrupts the received
timing clock, bit 12 NACKs monitor accesses, bit 13 disconnects PGP RX, and bits
16–31 supply deterministic raw sensor stimulus. Default `0x19000000` means no
faults, temperature 25°C and PAC raw seed `0x1900`. Runtime fault controls and
status are Bicep-specific; Rev1 retains its existing peripheral fixtures.

Observation slots refer to connector models, not DUT internals:

| Board | Slots | Units / meaning |
|---|---|---|
| Row | 0–31 | Physical RS0–31 differential Thevenin voltage, µV |
| Column | 0–7 / 8–15 / 16–23 | SAFB / SQ1FB / SQ1Bias differential Thevenin voltage, µV |
| Column | 24–31 | TES loop current, nA |
| Column | 32–39 | SA bias differential Thevenin voltage, µV |
| Bicep column | 40–47 | ADC input differential voltage, µV |
| Bicep column | 48–63 | Slow SQ1 DAC pin voltage, µV |

Unused slots are zero; an unsettled/out-of-range analog observation uses signed
`0x80000000`. The TES legacy harness interface carries opposite signed currents;
it is not a pair of voltages. Row and fast-column sources retain their output
impedances for the detector/load harness to resolve.

## Model scope and validation

Analog models are nominal functional circuits, not settling, noise, calibrated
reference or transistor models. Bicep uses the traced row reversal within each
8-output bank, 1.25-V AD9767 reference, 49.9-kΩ row bleeders, and the selected
schematic-note fast-DAC resistances (SAFB 3.48 kΩ, SQ1FB 1 kΩ, SQ1Bias 4.99 kΩ).
The column model includes the drawn fast-SQ1 population, both AD5679 devices,
eight AD5542s and the TES relay/compliance model with a fixed nominal 120-Ω loop.
Slow SQ1 DAC outputs are observable but do not feed the drawn detector path.
The external-reference AD5679 model inhibits output until the production
initialization disables its internal reference; it does not simulate contention.
Digital carrier rails settle independently of analog enable; analog rails follow
it. The simulation-only startup timeout allows the real SPI initialization to
complete; hardware timing constants are unchanged.

The PAC1954/TMP451 models now live in SURF and use `surf.I2cRegSlave` directly.
The models (`surf.Pac1954Model`, `surf.Tmp451Model`) are introduced
with [SURF PR #1553](https://github.com/slaclab/surf/pull/1553). This simulation
requires the matching model additions in SURF; the previous SURF revision
alone does not contain these entities. Model scope and standalone tests are
documented in SURF's [PAC1954 guide](../../submodules/surf/devices/Microchip/pac1954/README.md)
and [TMP451 guide](../../submodules/surf/devices/Ti/tmp451/README.md).

PAC1954 models implement the used 1/2/3/4-byte transactions, refresh-dependent
snapshots, active/latched configuration, readable sample count, identification,
unsigned overvoltage alert/read-clear and injected NACKs. Raw stimulus is a test
pattern, not a physical rail power calculation. Seven-byte accumulators, SMBus
block/count mode, generalized alert filters and arbitrary auto-increment bursts
are outside this subset. Register semantics are based on the
[Microchip PAC195x data sheet](https://docs.rs-online.com/8b9c/A700000008496973.pdf).
TMP451 models implement byte accesses, coherent temperature fractions,
configuration/range changes, high-limit alert and injected NACKs. Conversion is
accelerated to 100 µs; local and remote temperatures share the supplied stimulus.
XADC thermistor voltages are not analog sensor models in this fixture.

Local checks:

```bash
.venv/bin/pytest -q tests/warm_tdm/system_sim
.venv/bin/pytest -q tests/warm_tdm/board_support
```

These exercise real reusable digital models and analyze board/top integrations
against actual child interfaces. They do not replace vendor primitives or prove
PGP/PLL/ADC system operation. Run full vendor scenarios against a fixed source
and submodule candidate, retaining the manifest, tool/executable provenance,
scenario hash, seeds, logs and captures together. Keep complete, split and
interrupted runs distinct: a set of passing peripheral and acquisition reruns
does not establish one uninterrupted pass after all injected faults. Record
observed drops separately from functional readout/mask correctness.

Expected connector mappings must remain independent of DUT lookup tables and
Python conversion functions. Validate normal analog-model initialization as
well as settled values; temporary initialized copies do not qualify startup.
Keep direct-access, PGP-ring, integer/FP and pre-rename Rev1 comparison evidence
identifiable by configuration. Bicep acceptance and candidate-specific results
belong to [#111](https://github.com/slaclab/warm-tdm/issues/111); successful
co-simulation does not complete physical hardware acceptance.
