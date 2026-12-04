# Software and RTL regressions

Run commands from the repository root. Test results describe the exact source,
submodule and configuration used; a unit-model pass is not vendor-IP,
full-system, synthesis or physical acceptance.

## Environment and collection

Install Python, make and GHDL, initialize the repository submodules, then use:

```bash
bash scripts/setup_regression_env.sh
make rtl_import
.venv/bin/python -m pytest software/tests -q
.venv/bin/python -m pytest tests/warm_tdm/adc_dsp -n 4 -q
```

The bootstrap creates `.venv`, installs the repository/regression dependencies,
and links an existing `~/ruckus` or clones ruckus at the repository root.
The GHDL import populates `build/SRC_VHDL/{surf,warm_tdm}`. This import tree is
distinct from Vivado's `firmware/build/<Target>` outputs.
`WARM_TDM_IMPORT_ROOT` can select another imported source tree.

`pytest.ini` defaults to `tests`, so name `software/tests` explicitly when
running the software suite. Use pytest collection for pytest modules;
`unittest discover` does not collect their module-level test functions.
Rogue/MemEmulate scripts named `rogue_*_smoke.py` are explicit runtime checks,
not ordinary pytest collection. See the [operations guide](../docs/operations-api.md#local-regression-checks)
for their environment and commands. Do not launch hardware-connected scripts
as part of a generic unit-test run.

## Deterministic RTL checks

The shared runner is [regression_utils.py](common/regression_utils.py).
Benches use explicit SURF source allowlists and thin VHDL wrappers. DSP unit
benches inject decoded timing/accumulation records; whole-path benches include
the real accumulator and feed emitted DAC writes back to subsequent visits.
This isolates arithmetic/state failures from timing-PHY or wafer-model behavior.

| Coverage | Maintained entry point |
|---|---|
| Integer P/I/D and reset behavior | `warm_tdm/adc_dsp/test_AdcDsp.py` |
| Fractional state, ties, seed and RAM/debug behavior | `warm_tdm/adc_dsp/test_AdcDsp_fractional.py` |
| Masking and integral-only clears | `warm_tdm/adc_dsp/test_AdcDsp_lifecycle.py` |
| Flux direction, signed transport and anti-windup | `warm_tdm/adc_dsp/test_AdcDsp_flux.py` |
| Multi-wrap boundaries, configuration and scheduling | `warm_tdm/adc_dsp/test_AdcDsp_multi_flux.py` |
| Queued DAC writes under AXI stalls | `warm_tdm/adc_dsp/test_AdcDsp_delivery.py` |
| Frozen pre-split stimulus and intentional differences | `warm_tdm/adc_dsp/test_AdcDsp_bitexact_compare.py` |
| FP controller with explicit binary32 models | `warm_tdm/adc_dsp/test_AdcDspFp.py` |
| Independent arithmetic oracle | `warm_tdm/adc_dsp/test_fp_models.py` |
| Native acceptance bench with local test models | `warm_tdm/adc_dsp/test_AdcDspFp_native.py` |

`SIMULATION_G` selects inferred FIFO/RAM paths where needed by GHDL; it does
not model Xilinx arithmetic cores. The FP pytest explicitly requires GHDL and
uses test-only finite binary32 models. Their oracle uses independent exact
arithmetic. Do not select VCS through `WARM_TDM_SIM` to turn this into a
generated-IP test: use the native target below.

The carrier/startup regression checks both Rev1 and Bicep profiles:

```bash
.venv/bin/python -m pytest tests/warm_tdm/board_support software/tests/test_bicep_register_profiles.py -q
```

The same suite executes the Rev1 and Bicep target loaders and checks the renamed
release catalog against the aggregate Makefile. It resolves row-address widths
from RTL defaults and executed Tcl overrides, checks the target catalog's
advertised depths, and reconciles checked-in simulation presets with their
corresponding hardware targets. CLI defaults, row-depth guidance and compatibility
names can be checked with `python -m pytest software/tests/test_board_selection.py -q`.

The monitoring trees have an additional actual-Rogue check:

```bash
python -m pytest software/tests/test_bicep_monitoring.py -q
```

Use a Rogue-capable Python environment with `firmware/submodules/surf/python`
on `PYTHONPATH`. It loads the production common/core dependencies without the
GUI/amplifier package imports and starts both profile trees against memory
emulation; it also checks compatibility classes. Unsupported board selections
are checked at the CLI boundary by `test_board_selection.py`.
It skips explicitly without Rogue. Transport and sensor-driver
checks live in the [SURF I2C tests](../firmware/submodules/surf/tests/protocols/i2c/README.md).
Those check wire transactions and modeled register access, not physical sensor
accuracy or a Vivado build.

The DAC startup cases exercise the separate production `WarmTdmConfig` and
`WarmTdmBoardStartup` modules, `WarmTdmDacStartup`, the production
`WarmTdmDacHandshake` bridge, row/fast DAC sequencers, `FeSpi` (including
`SerialDacDriver`) and SURF SPI/shadow RAM. Focused bridge cases check one/four
engines, independent clocks/resets, two-stage control CDC, three-cycle status
CDC/reduction, AXI-local status, stopped timing clocks and Rev1 restart delay.
They check the legacy delay and reset/reinitialization, initialized versus
normal RAM codes, and inhibition/release of normal timed updates. The serial
subsystem checks cover legacy three-chip and BICEP two-chip FE SPI, all eight
TES selects, shadow reads, TES control registers and partial-write rejection, output gating,
and legacy power-up LDAC behavior. Pin scoreboards decode all
initialization writes and check select/strobe separation. Parallel DAC RAM returns
nonzero fixture values to verify that initialization ignores stale tables; AXI
CDC transport is substituted in that fixture. Tests also cover faults, rearming,
stopped timing clocks, stale acknowledgements and power loss during a host SPI
transaction. Bicep host-write coverage decodes all 16 channels on both slow DACs,
in addition to the eight TES selects. These are functional tests, not routed
timing or analog acceptance.

With Rogue, NumPy, SciPy, SymPy and the regular Warm-TDM dependencies installed,
test the Bicep column/row trees and conversions with:

```bash
PYTHONPATH=firmware/python:firmware/submodules/surf/python \
  python -m pytest software/tests/test_bicep_column.py software/tests/test_bicep_row.py software/tests/test_board_selection.py -q
```

The test uses real Rogue transactions against recording memory, including all
slow/TES channel addresses, load ordering, staged writes, failure propagation,
integer/FP tree construction and independent conversion equations. Rev1 model
defaults are checked separately. It does not simulate the analog circuit or
establish ADC pattern/alignment, physical channel identity or gain/compliance.
The row tests exercise all 32 physical RS register addresses, logical RowMap
slot 127, explicit zeroing and the nominal differential/bleeder circuit model.
These memory-peer tests do not execute RTL. `WarmTdmSystemSim` now provides
Rev1 and Bicep board assemblies; full vendor-system qualification remains open.

Run `.venv/bin/pytest -q tests/warm_tdm/system_sim` for strict configuration,
manifest identity, generated-build selection, real-child interface analysis and
pin-level I2C/SPI/DAC model regressions. Interface analysis uses real entity
signatures but does not elaborate vendor primitives. The behavioral bench uses
real SURF I2C/SPI logic and checks sensor snapshots, widths, alerts/NACKs,
reference/LDAC/reset behavior, row mapping and output inhibition.

`test_row_dac_mapping.py` separately checks all 32 physical RS outputs for both
profiles using real SURF AXI crossbar/CDC and inferred RowMap/FasOn/FasOff RAMs.
Its pin decoder derives bank/channel names independently of the RTL map. It
covers ManualSet, manual table writes, ManualRowOn/Off, timed slots 96..127,
disabled/foreign-board entries, output inhibition and reinitialization.
The unused vendor block-RAM branch
has a guard that fails if selected. The output model checks staging and strobe
behavior, not full DAC device timing or analog settling. Run it alone with:

```bash
.venv/bin/python -m pytest tests/warm_tdm/board_support/test_row_dac_mapping.py -q
```

The frequency-monitor CDC regression elaborates the actual `TimingTx`
instantiations with real SURF `SyncClockFreq`/FIFO logic and distinct clocks.
It checks that both results progress and change only on the destination clock.
The common-clock bypass fails this deliberately different-frequency stress case,
but passes the same check with ideal aligned 125 MHz clocks. Production AXI/TX
clocks share a reference; this test does not establish a historical hardware
failure, model metastability or qualify routed timing.

After fresh Vivado 2024.1 builds, run the read-only CDC audit in a new evidence
directory (use a checkpoint built with the current BICEP XDC clock groups):

```sh
vivado -mode batch -source tests/warm_tdm/board_support/audit_bicep_cdc.tcl \
  -tclargs /path/to/new_routed.dcp /path/to/new-evidence
```

Review detailed crossings, clock interactions, ignored exceptions, bus skew and
remaining setup/hold failures. The known XPM Gray max-delay overrides require
physical qualification; the audit produces evidence, not an automatic CDC waiver.
The audit also requires 11 rail-good and one temperature-alert stage-zero input
pins and records their names in `status-input-endpoints.txt`; a missing endpoint
stops the audit. Local target tests check these selectors against RTL-derived
instance paths and modeled register names, not a synthesized netlist.


It covers reset/analog requests, independent carrier and ring identity, raw
rail-good status, every regulator-output mode combination, reset/stopped power
clocks, physical thermistor P/N routing, and invalid mapping rejection. It also
analyzes changed integration RTL and existing row/column tops against actual
child entity declarations. The Python checks use fake PyRogue nodes to check
schema compatibility; they do not exercise Rogue transport. The RTL fixture
contains no vendor models, so these passes do not validate XADC conversions,
PLL/polarity correction, regulator circuits, full target elaboration or bitfiles.

The companion `test_timing_power.py` drives the actual TimingTx AXI register bank
and checks HIGH/OSC modes, atomic SLVERR rejection, all BICEP divider values,
shared phase, pulse widths, boundary transitions, reset and sequence progress.
It uses the production AXI crossbar and encoder, with ideal clock/reset wiring,
a same-clock AXI transport, zero-output row RAM and a stubbed serializer. It
does not validate PLL behavior, CDC, row RAM contents or the serial timing PHY.

`test_bicep_targets.py` executes all three development target loaders with Vivado
operations stubbed and checks complete port/pin coverage, duplicate assignments,
bank-voltage I/O standards, native RX clock polarity and profile-specific ports
against the October schematic transcription. The interface-analysis test also
includes both BICEP wrappers. These checks do not replace Vivado package
legality, full elaboration, clock DRC or electrical verification.

The [ring RX buffer characterization](warm_tdm/pgp_ring/test_rx_buffer.py) runs
directly from the checked-out SURF sources with GHDL:

```bash
.venv/bin/python -m pytest tests/warm_tdm/pgp_ring/test_rx_buffer.py -q -n 3
```

It checks one versus multiple queued 4 KiB read-sized replies, a blocked sink,
the simulation ready-handshake mismatch, and framing of fresh probes after
loss. Some cases deliberately expect overflow/loss: passing these tests records
the limitation, not full-ring stability. GTX, SRP request admission, router
arbitration and RSSI are outside this bench. See the
[ReadAll investigation](../docs/plans/register-timeout/README.md#width-10-bound-investigation).

The production ring control and recovery suite is:

```bash
.venv/bin/python -m pytest tests/warm_tdm/pgp_ring/test_ring_control.py -q -n 3
```

The runner builds isolated GHDL libraries from the checked-out sources. Cocotb
owns stimulus and scoreboards in `ring_control_cocotb.py`; `pgp_ring/tb/` contains
only topology, clock/link models and flattened production interfaces.

All five new ring fixtures use this split: collection/broadcast, router
admission, congestion, overflow recovery and native PGP status. Their behavioral
checks belong in cocotb, including packet construction, scoreboards, fault
injection and parameter sweeps. VHDL remains appropriate for record packing,
multi-board connectivity, clocks and PHY/status transport models. These are
test-specific topologies, rather than reusable production interface wrappers.
The older RX characterization bench remains a historical reproducer; it does
not need conversion to add the new behavioral coverage.

This follows [SURF's regression guidance](../firmware/submodules/surf/tests/README.md)
with a deliberately isolated launcher. It reuses one source analysis per pytest
worker, supports a temporary compact-record package, and owns the GHDL process
group so a timeout also terminates LLVM GHDL's child executable. The separate
pytest and cocotb files keep that build/cache machinery out of the simulator
module. Case-specific logs/results and worker-specific libraries isolate runs.
The small stream driver handles packed lanes and sixteen SSI user bits; it
drives on falling edges and checks ready at the accepting rising edge, before
registered outputs change after `TPD_G`. A helper that checks ready after that
delay would observe capacity for the next transfer instead.

It checks 2/3/8-board collection and broadcast, congestion with delayed status,
packet admission and forwarding, missing-tail recovery, and ordered overflow
termination without subsequent traffic. It also checks native PGP status
latency with both VCs active and idle, and analyzes PgpCore against the real
SURF entity interfaces. Unlike the characterization above,
healthy flow-control cases must not overflow and fresh recovery probes must all
arrive correctly. See the [ring guide](../firmware/common/warm_tdm/doc/PGP_RING.md#isolated-regression)
for model limits and the `WARM_TDM_RING_FULL_RECORDS=1` option. The default build
reduces unused AXI record capacity in a temporary package for simulation speed;
configured stream and FIFO widths are unchanged.

Integer coefficients use signed Q1.23: `1 << 23` is -1, while `(1 << 23)-1`
is the largest positive coefficient. FP coefficients are binary32.
Match coefficient encoding, DAC polarity and row width to each bench.

The [frozen reference](warm_tdm/adc_dsp/golden_refs/presplit_rtl/README.md)
is historical evidence. Do not regenerate it to make changed arithmetic pass.
Retained-feedback comparisons use a shared historical prefix and independent
expectations for intentionally different later visits. Keep exact state,
stream-format and exactly-once DAC-delivery assertions alongside that comparison.

### Timing RX vendor-model regression

With Vivado **2024.1** on PATH, run the production TX/RX serial link using XSim:

```bash
python3 tests/warm_tdm/board_support/run_timing_rx_xsim.py build-evidence/timing-rx
python3 tests/warm_tdm/board_support/run_timing_rx_xsim.py build-evidence/timing-rx-negative --negative-control
```

`TimingRxPolarityTb` drives the same serialized data into a legacy receiver and
one with the BICEP clock pair physically crossed. It uses actual PLL, IDELAY,
SERDES, encoder/decoder, AXI CDC and row RAM implementations. Checks cover
initial lock, recovered word-clock phase, row indices, sample-window alignment,
run boundaries, PLL reset/relock and clock loss followed by the existing software
`ResetPll` recovery command. The negative control disables compensation and must
fail the phase assertion. Clock-loss injection produces the expected vendor
warning that the PLL must be reset when its input clock returns.

The runner records source paths and tool output in the supplied output directory,
rejects unbound components, and requires an explicit test pass marker. It does
not open a Vivado implementation project. These checks establish simulation
behavior, not routed timing closure or physical link margin.

## Generated IP and full-system simulation

The [Ethernet bandwidth regression](warm_tdm/ethernet/test_bandwidth.py) checks
the shared SRP/data payload budget at 1G and 10G, both full-duplex directions,
partial beats, sidebands, stalls, idle credit and reset using the real SURF
SimLink pacer. It also checks the WarmTdmSystemSim build selector:

```bash
.venv/bin/python -m pytest tests/warm_tdm/ethernet/test_bandwidth.py -q
```

This isolated GHDL test excludes sockets, RSSI/UDP/MAC overhead and vendor IP.
See [Ethernet bandwidth](../firmware/simulations/WarmTdmSystemSim/README_cosim.md#host-connection)
for build selection and the payload model's limits.

Run [AdcDspFpTb](../firmware/simulations/AdcDspFpTb/README.md) with generated
Xilinx cores for converter/FMA boundaries and scheduling. Its GHDL model run
checks the bench, not vendor equivalence. Record source/XCI/submodule revisions
and actual simulator/tool versions; include both signs around half-integers,
wrap boundaries, first-visit seeding and clipping paths.

For the full system use [WarmTdmSystemSim build/server instructions](../firmware/simulations/WarmTdmSystemSim/README_cosim.md)
and [client/harness instructions](../software/cosim/README_cosim.md).
The documented tool split is Vivado 2025.1 + VCS X-2025.06 for WarmTdmSystemSim simulation
and Vivado 2024.1 for bitfiles. The old `_meta` VCS/cocotb recipe is superseded.

Record integer/FP selection, source/submodule revisions, fixture profile,
variation seed, response shaping, TES scaling, logical/physical row map,
sample timing, gains and applied initial DAC state. Measure the local plant
slope before interpreting gain sign or comparing controllers. A low error at
P=0 is not disturbance rejection. Compare matched visit counts, step/reversal
stimuli and loss counters; different model operating points do not establish
an intrinsic fixed/FP performance difference.

Exercise direct and VirtualClient trees, save/restore, enabled columns, masks,
start/stop/reseed and readout. The active [SQ1 investigation](../docs/plans/pid-cosim-verification/SQ1_RETUNE.md)
and [TES-scaling handoff](../docs/plans/tes-scaling/PROGRESS.md) explain unresolved
fixture/capture questions. Historical tuning values are not universal presets.

## Builds, physical acceptance and evidence

Build the affected integer/FP target matrix with **Vivado 2024.1**, including
supported row depths, PID-debug/memory options and release packaging. Record
timing, utilization, image identity/checksum and software/register compatibility.
Modeled cycle measurements do not bound XPM, AXI or physical DAC latency.

[#90](https://github.com/slaclab/warm-tdm/issues/90) owns framework/CI work;
[#70](https://github.com/slaclab/warm-tdm/issues/70) owns controller/system/build
acceptance; [#82](https://github.com/slaclab/warm-tdm/issues/82) owns frame/file
acceptance. Store revision-specific results there, including failed or skipped
checks and coverage limits. Physical lock/noise/bandwidth and board coverage
remain separate from simulation. Follow the [workflow](../docs/WORKFLOW.md).
