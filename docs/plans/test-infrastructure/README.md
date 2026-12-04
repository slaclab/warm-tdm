# Test coverage, scenario runners and source organization

## Goal and scope

Make the regression suite easier to discover, run and interpret, while adding
targeted system checks at the boundaries between software, RTL, transport and
modeled electronics. Preserve the existing software, focused RTL, vendor-IP,
system-cosimulation and hardware verification layers. Keep exhaustive arithmetic
and parameter sweeps in focused tests; use system simulation to verify their
integration.

This is the proposed workstream from the December 2026 test review, not an
implemented runner or a record of passing acceptance. No source moves, scenario
changes or CI changes have been made by writing this plan. Existing fixed-candidate
remote runs and their evidence must remain untouched; structural changes require
a fresh build identity and affected reruns.

Implementation and acceptance of this workstream are tracked in
[#112](https://github.com/slaclab/warm-tdm/issues/112).
Framework/CI work relates to [#90](https://github.com/slaclab/warm-tdm/issues/90).
Feature acceptance remains with its owning issues: controller/system/build
[#70](https://github.com/slaclab/warm-tdm/issues/70), frame identity
[#82](https://github.com/slaclab/warm-tdm/issues/82), Bicep
[#111](https://github.com/slaclab/warm-tdm/issues/111), and operations/stop-zero
[#68](https://github.com/slaclab/warm-tdm/issues/68) /
[#86](https://github.com/slaclab/warm-tdm/issues/86). Reconcile implementation
scope with those records before execution. This note supplies design and migration
guidance; live acceptance checklists and candidate results belong on issues under
[the workflow policy](../../WORKFLOW.md).

## Current structure and concrete gaps

The source inspection used candidate `03c5df14`. Recheck these findings against
the implementation branch before changing code.

| Area | Existing entry points | Work needed |
|---|---|---|
| Discovery and CI | [Regression guide](../../../tests/README.md), `pytest.ini`, `.github/workflows/warm_tdm_ci.yml` | Bare pytest collects `tests/`, omitting `software/tests/`; CI uses unittest discovery and misses module-level pytest cases. Explicit Rogue smoke scripts need their own environment and execution. |
| Focused RTL | `tests/warm_tdm/{adc_dsp,board_support,pgp_ring,ethernet,system_sim}` | Preserve the substantial arithmetic, startup, mapping and recovery coverage. Make fixture fidelity, substitutions and runtime visible. Retain important one-off regressions in maintained suites after auditing their evidence. |
| System configuration | `software/python/warm_tdm_sim/{config,client,elaborate}.py` | Retain configuration validation, live identity checking and executable provenance; separate scenario selection from machine configuration. |
| Broad system scenario | `software/cosim/verify_system_sim.py` | Extract independently selectable scenarios. Readout currently checks finite populated data for rows 0/1 and one masked pair, without a complete known-stimulus/count/ordering oracle. PGP fault recovery is inside the Bicep-only branch. |
| Older cosim readout checks | `software/cosim/verify_cosim_readout.py`, related unit/smoke fixtures | Reconcile legacy file-channel assumptions (`0..7` PID and coordinator-only channel 9), fixed 256-row masks, and PID-format/capture-boundary handling with current contracts. |
| Frame checks | `software/hwtest/verify_frame_header.py` | Share current validators across environments and require expected boards/streams, rather than only validating whichever frames arrived. Add timebase/order checks with explicit reset semantics. |
| Lifecycle and outputs | `verify_cosim_readout.py`, `verify_cosim_tuning.py`, `verify_cosim_stop_zero.py` | Reuse existing ownership/cancellation/restart tests. Extend register-level stop/zero checking to modeled connector outputs and selected fault/reconnect cases. |
| Source organization | Shared `sim/`, DSP `wrappers/`, `software/tests/` | Separate reusable models from executable benches, colocate test-only fixtures, and consolidate collection without losing import or build compatibility. |

Use the existing [cosim guide](../../../software/cosim/README_cosim.md),
[system build guide](../../../firmware/simulations/WarmTdmSystemSim/README_cosim.md),
[ring guide](../../../firmware/common/warm_tdm/doc/PGP_RING.md), and
[frame contract](../../../firmware/common/DataChannelization.md) as maintained
references. Keep the full file inventory in the regression guide, rather than
copying it into another progress document.

## Fidelity and execution policy

- Software mocks and Rogue/MemEmulate checks establish software behavior and
  plumbing. They do not execute the FPGA or establish analog behavior.
- GHDL/cocotb checks execute selected production RTL. Record inferred memories,
  arithmetic substitutes, generated fixtures and modeled links. The focused PGP
  suite excludes GTX; its native PGP bench operates at decoded symbols.
- Vendor tests cover selected generated IP, PLL/SERDES or GTX models. Preserve
  the focused timing-RX and generated-FP benches as independent entry points.
- WarmTdmSystemSim `PgpRing` includes the production PGP path and vendor GTX
  models. A short connectivity scenario should avoid ADC alignment, telemetry
  sweeps and detector tuning. Minimize tree initialization and unrelated polling
  so the software setup does not recreate that cost.
- `Direct` is suitable for detailed single-column/coordinator board and DSP
  scenarios. It does not establish follower acquisition or multiboard routing.
  No fast full-system stream-level ring backend is currently promised; adding
  one would require a separate fidelity decision and comparison with GTX runs.
- Simulated Ethernet uses TCP bridges and an idealized shared SRP/data payload
  budget at 1/10 Gbit/s, with separate TX/RX budgets and 125/156.25 MHz clocks.
  It excludes PHY/MAC/UDP/RSSI behavior, overhead and retransmission. Keep those
  obligations with dedicated transport or physical tests.
- Hardware builds, routed timing/CDC, physical links and calibrated analog
  acceptance remain separate. Use Vivado 2024.1 for hardware builds and the
  documented 2025.1/VCS X-2025.06 system-simulation toolchain. Record versions
  for focused vendor targets independently.

## Proposed system scenarios and stronger checks

Names below are proposed selectors, not existing command-line options. Preserve
the current scripts as compatible launchers while extracting reusable checks.

| Scenario | Required checks and boundaries |
|---|---|
| `connectivity` | Live build identity; timing and PGP link readiness; expected address of every board; distinct reversible register writes/readbacks to detect aliasing; small known packets through both VCs with destination/order checks; bounded link interruption and recovery. Support Rev1 and Bicep. Verify a suitable loopback/test endpoint exists before choosing the packet injector. |
| `startup` | Cold startup, power qualification, rejected early arm, initialization, explicit arm, reset/reinitialization, telemetry/NACK recovery and connector mappings. Separate family-common checks from Bicep-specific controls; do not qualify startup using preinitialized temporary models. |
| `readout` | ADC alignment, known per-board/channel/row stimulus, expected values within declared model/quantization tolerances, sample counts/order, stream/body/file identity, timestamps, masks and repeated acquisition. Cover readout, PID-debug and waveform where selected; an absent required stream fails. |
| `recovery` | Register traffic concurrent with acquisition; downstream stalls and bounded overload; loss accounting; intact fresh frames after recovery; link/clock faults and selected resets with traffic pending. Check output inhibition, deliberate rearming and successful new acquisition. |
| `closed_loop` | Existing integer/FP steady, step and flux-jump scenarios on validated fixtures; residual and disturbance rejection, signed/multiple wraps, stop/restart and channel isolation. Use matched simulated visits and documented gains/operating points. Nominal results do not qualify nonzero variation seeds. |
| `full_sequence` | Execute the applicable scenario chain without restarting the simulator, including acquisition after injected faults. Retain this integration gate alongside independently initialized scenarios. Split passes do not establish an uninterrupted pass. |

Strengthen the checks in stages:

1. Repair validators first. Use shared channel/format definitions and actual
   row depth for routing and masks, while retaining independent raw-byte and
   known-value expectations so a decoder bug cannot validate itself. Update
   synthetic fixtures and test rejection of empty, missing, duplicate,
   misrouted, malformed and truncated data. Audit tolerances for capture-boundary
   PID fragments; accepted exceptions need explicit evidence and limits.
2. Add deterministic stimuli with distinct identities across boards/channels
   and selected rows. Check all required streams, per-stream ordering and
   contract-defined timestamps/reset behavior. A nonzero timestamp alone is
   insufficient; do not infer external synchronization from the timestamp field.
3. Cover sparse/reordered row schedules, the highest supported logical slot,
   all-masked acquisition, unmask/restart, and follower-board masks. Keep broad
   boundary sweeps in focused tests and sample them in system tests.
4. Separate a defined normal no-loss traffic envelope from deliberate overload.
   Under overload, require correctly reported drops/abort framing and intact
   subsequent frames. Include multiple boards, concurrent SRP/data and selected
   1G/10G pacing cases. Preserve the EventBuilder dropped-header/recovery
   regression in a maintained focused bench after locating its original evidence.
5. Correlate nonzero/run/stop-zero and fault inhibition with modeled DAC/connector
   observations, not only register readbacks. Extend existing ownership,
   cancellation and repeated-run checks to selected client/server reconnect and
   reset boundaries; never let a hardware helper target hardware implicitly.
6. Add controlled ADC-to-accumulator/DSP-to-DAC checks where current scenarios
   only establish finite samples. FIR coefficient writes need a separate
   known-response test on a fixture that actually enables the FIR. Extend the
   supported configuration explicitly before claiming that optional coverage.

Model qualification remains explicit: detector equations, reference/LDAC
startup, peripheral register subsets and analog observations must be validated
by their focused suites. Keep physical settling/noise/calibration and unsupported
sensor transactions outside the functional claims.

## Runner, matrix and reporting

Provide one discoverable way to list suites and select scenarios/configurations,
with metadata for subsystem, environment, fidelity, prerequisites, expected
artifacts, supported combinations, limitations and measured runtime. Keep the
configuration manifest authoritative for board/PID/transport/load structure.
Record seeds and scenario hashes separately with each result. A selected required
scenario must fail configuration validation if unsupported, rather than silently
skip or return a partial pass.

Use simulation ticks, completed visits or sample/frame counts as behavioral
completion conditions, with wall-clock watchdogs for hangs. Preserve real
transport deadlines and bound process teardown; a scenario timeout does not
automatically interrupt an in-flight Rogue transaction. Establish known state
between independent scenarios, restore owned settings and report cleanup failure.
Write incremental evidence atomically so interruption retains completed checks;
missing final completion remains incomplete, never PASS. Share lifecycle/reporting
infrastructure and validators across direct-tree and VirtualClient execution.

Reuse a compiled simulator only when its configuration/source identity and
executable provenance still match. Parallel runs need disjoint endpoints,
outputs and isolated source/build workspaces. Continue using detached remote
runners, real exit codes and task-owned cleanup. Retain logs/captures outside
tracked source with source/submodule/tool identities and live manifest checks.

Use a bounded matrix rather than every cross-product:

| Layer/configuration | Intended use |
|---|---|
| Software and focused RTL suites | Routine regressions; broad arithmetic, mapping, boundary and fault sweeps |
| Rev1/Bicep single-column Direct | Detailed supported startup/peripheral/readout scenarios; integer/FP comparison on supported Rev1 fixtures |
| Rev1/Bicep two-column + one-row PgpRing | Short vendor connectivity plus limited all-stream acquisition/recovery; retain selected full sequences |
| Rev1 FP with PgpRing | Floating-point datapath and multiboard integration after validator/fixture qualification |
| Rev1 1G versus 10G | Clock/payload-backpressure coverage under controlled load, not Ethernet-stack qualification |
| Three-column + one-row rings, both families | Maximum currently supported system-sim ring size and channel/file routing |
| Selected seeds, loads, row depths, debug/filter settings | Add only with explicit configuration support, appropriate scenario prerequisites and independent expectations |

Bicep currently supports Int/1G/7-bit profiles; mixed-family rings and multiple
row boards are rejected. The stock broad scenario assumes a supported 32-row
single-bank load. Other detector profiles, high-row tests and nonzero variation
need suitable setup/checks, not just another YAML file. Separate fast CI, extended
GHDL, Rogue-enabled, vendor integration and bench execution profiles; measure
runtimes before setting budgets. CI must report missing dependencies/skips and
must not turn an entirely skipped required suite green.

## File-structure changes

Keep subsystem directories under `tests/warm_tdm/`. Preserve these boundaries:
`firmware/simulations/` owns executable HDL targets, `software/cosim/` owns
simulation clients/orchestration, `software/hwtest/` owns bench launchers, and
`software/python/warm_tdm_sim/` owns importable simulation configuration/control.

| Move or cleanup | Conditions and related edits |
|---|---|
| Three DSP wrappers from `firmware/common/warm_tdm/wrappers/` to `tests/warm_tdm/adc_dsp/tb/` | Confirm consumers, update source allowlists/imports and native/comparison benches. Keep wrapper interfaces unchanged. |
| `Rev1ColumnBoardTb.vhd` out of shared `sim/` | Check consumers; give the interactive bench an explicit target under `firmware/simulations/` if retained. Retirement requires confirming it has no remaining purpose. |
| `software/tests/` to `tests/software/` | Update pytest discovery, CI, imports, relative-root calculations, smoke commands, notebooks and docs. Preserve explicit Rogue/environment requirements and stable external entry points where needed. |
| Shared cosim/bench checking logic | Extract validators and reusable check sequences into a neutral importable module after auditing consumers. Keep launchers in their environment-specific directories; remove cosim's dependency on importing a hardware launcher via ad-hoc path changes. Final module location is an implementation decision. |
| Standard fixture naming | Use `test_*.py` launchers, `*_cocotb.py` stimulus/checks and local `tb/` VHDL where useful. Split combined files incrementally; document generated benches and extract substantial embedded HDL when it improves readability. |
| Older/compatibility models | Document remaining consumers before deprecation or removal. Preserve frozen `golden_refs/`, source-pinned evidence and useful historical links. Do not alter reference results to make new code pass. |

Split the reusable model library after the earlier, smaller moves:

```text
firmware/common/warm_tdm/sim/
├── boards/       # Rev1/Bicep board assemblies
├── feb/          # Front-end assemblies and analog front-end components
├── devices/      # DACs, monitors and register/device models
├── detector/     # Detector models, harness, loads and WaferSimPkg
└── support/      # SimPkg, SystemSimControl and EthSimBandwidth
```

The present ruckus loader loads a flat directory. Add explicit directory/source
loads and verify library/file types, analysis dependencies and simulation-only
classification. Update GHDL lists, wrappers, Tcl, Python paths, generated-build
identity inputs and documentation links. Keep vendor/upstream models in their
own packages; do not copy SURF/ruckus sources into the project. Keep generated
output in ignored build/evidence directories.

## Implementation order and validation gates

| Phase | Deliverable | Validation before proceeding |
|---|---|---|
| 1. Baseline and validator repair | Inventory/catalog, current-format validators and updated synthetic fixtures | Record collection and environments; exercise valid and deliberately invalid data, all board/stream identities and supported row widths; run affected software and real-Rogue smoke checks. |
| 2. Discovery/CI and small moves | Complete intended pytest collection, environment-specific execution profiles, colocated DSP fixtures/standalone bench | Compare collected test identities and parameter coverage before/after moves; run affected RTL/native benches and notebook/import checks; CI actually executes the intended cases. |
| 3. Scenario extraction | Short GTX connectivity, selectable existing scenarios, shared setup/reporting and full-sequence mode | Prove incompatible selections fail; interrupt a run and check partial evidence/cleanup; run connectivity for both families and compare extracted checks with the original scenario obligations. |
| 4. System coverage | Deterministic readout, all-stream identity, connector stop/zero, lifecycle and congestion/recovery | Run short representative direct/ring/int/FP cases and deliberate negative controls; retain a fixed-candidate uninterrupted full sequence. Record scope and losses explicitly. |
| 5. Model-library reorganization | Explicit model subdirectories and repaired source loaders/links | Clean GHDL and vendor builds from fresh workspaces; verify simulation-only loading and all affected targets; compare scenario results at the declared compatibility boundary. |
| 6. Broader matrix and maintained guidance | Selected max-board, bandwidth, boundary and variation coverage; measured run budgets | Publish reusable commands/catalog in the regression and cosim guides; record candidate outcomes on owning issues, with unsupported/skipped/incomplete cases explicit. |

Keep path-only migrations separate from behavioral fixes so reviewers can assess
each. Update `tests/README.md`, both cosim guides, hardware-test instructions,
simulation-model documentation, CI and notebook references in the same change
as their affected interfaces. Use merges under the release workflow; do not
stage, commit or publish merely to facilitate a test run.

Next step: record the actual pytest collection and dependency/skip baseline,
then repair the current-format readout validators and their negative tests.
Reconcile issue-owned scope before starting the phased implementation. Retire
this handoff when its decisions are in maintained guides and remaining
acceptance/evidence is preserved on the owning issues.
