# Sensor-wafer model tests

These focused VHDL-2008 tests exercise the cold TES/SQUID model without the
vendor IP required by the full `WarmTdmSystemSim` simulation.

Run them locally with:

```bash
make test
```

All work-library objects and elaborated executables are written under
`firmware/build/WaferModelTb/ghdl/`. The repository-wide `build*` ignore rule
keeps that generated area out of Git. `make clean` removes only that test's
subdirectory.

The suite checks the literature-derived ideal low-inductance SQUID equation,
independent SSA/SQ1/row-FAS/chip-FAS parameter sets, the exact nested MUX
network, the fast 8-column `6x10` and `8x10` models, the old eight-channel `WaferSim`
interface, and elaboration of the physical BICEP3, NIST-50-row, and BA4
detector dimensions. It also checks a 12-column detector's `8+4` warm-board
mapping, unused-channel termination, and the dual-BA4 `8+8+(4+4)` mapping.
The harness checks use the typed differential warm/cold interface, and the
column test verifies that finite SQ1- and SSA-bias source impedances affect the
nonlinear operating point while zero impedance retains ideal-current mode.
The default lumped SSA profile is checked for a 6.6 mV peak-to-peak
SA-feedback sweep at its 55 uA bias point, within the 5--8 mV range observed on
hardware before warm amplification.
The group harness also checks that its differential SA-bias cable resistance
contributes `I*R` to the FEB's sensed voltage even when the intrinsic SSA is in
its zero-voltage state.
`Sq1FeedbackTb` sweeps the nominal 32-row detector through three SQ1 feedback
periods at 50/75 uA column bias and 150/163 uA row-select current. It checks
23 uA periodicity, positive/negative feedback symmetry, modulation amplitude,
and turnover in the SA sense voltage. It applies physical currents at the
harness input; it does not exercise DAC programming, the ADC, or the tuning
servo. Device variation is disabled for these nominal-period checks.
The NIST `5x10` bank factorization remains provisional until it is checked
against the mask schematic.

The full board, ADC, fixed-point PID, and event-builder paths remain VCS
integration tests under `../WarmTdmSystemSim`.
