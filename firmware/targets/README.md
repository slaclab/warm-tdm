# Firmware targets

Active targets are thin build configurations over shared board sources. The
release target catalog is [`../releases.yaml`](../releases.yaml); keep
the aggregate [Makefile](Makefile) aligned with it. Release procedure and branch
policy are in [`docs/RELEASE.md`](../../docs/RELEASE.md).

## Naming and source ownership

Names use `Function·FpgaBoard·Part·[FrontEnd]·[Pid]·[Coord|Eth]`:

- `160` and `325` identify XC7K160T and XC7K325T parts.
- `AwaXe` identifies the front end.
- For the split `ColumnFpgaBoard325` family, `Fp`/`Int` select the PID datapath
  (`USE_FLOAT_PID_G` = `true`/`false`), and the Ethernet type doubles as the
  coordinator marker: a `1G`/`10G` suffix = coordinator (`RING_ADDR_0_G=true`),
  while a bare name (no Ethernet suffix) = non-coordinator (`RING_ADDR_0_G=false`).
  Non-coordinators carry no Ethernet: `PgpEthCore` gates the Ethernet core on ring
  address zero (`GEN_ETH`), so `RING_ADDR_0_G=false` ties off the Ethernet
  interfaces and instantiates no core.
- Other targets retain the legacy `Coord` suffix for `RING_ADDR_0_G=true`
  (e.g. `RowFpgaBoard160Coord`, `ColumnFpgaBoard325AwaXeCoord10G`), which replaced
  the even older `0`/`Coordinator` suffixes.

Each `ColumnFpgaBoard325` target's `ruckus.tcl` is self-contained: it sets its own
generics (including `USE_FLOAT_PID_G`) and loads its own constraints directly. The
`Fp`/`Int` siblings differ only in `USE_FLOAT_PID_G`, and the `1G`/`10G`/bare
variants only in `RING_ADDR_0_G`/`ETH_10G_G` and the Ethernet XDC; keep the
matching families in sync by hand when editing shared generics.

| Target | RTL top |
|---|---|
| `ColumnFpgaBoard160` | `ColumnFpgaBoard` |
| `ColumnFpgaBoard160Coord` | `ColumnFpgaBoard` |
| `ColumnFpgaBoard325Fp` | `ColumnFpgaBoard` |
| `ColumnFpgaBoard325Int` | `ColumnFpgaBoard` |
| `ColumnFpgaBoard325Fp1G` | `ColumnFpgaBoard` |
| `ColumnFpgaBoard325Int1G` | `ColumnFpgaBoard` |
| `ColumnFpgaBoard325Fp10G` | `ColumnFpgaBoard` |
| `ColumnFpgaBoard325Int10G` | `ColumnFpgaBoard` |
| `ColumnFpgaBoard325AwaXeCoord10G` | `ColumnFpgaBoardAwaXe` |
| `RowFpgaBoard160` | `RowFpgaBoard` |
| `RowFpgaBoard160Coord` | `RowFpgaBoard` |
| `RowFpgaBoard325` | `RowFpgaBoard` |

The board tops live in `../common/warm_tdm/rtl/`, board simulation sources in
`../common/warm_tdm/sim/`, and pinouts in `../common/warm_tdm/xdc/`. Targets
select a top, generics, constraints, and build hooks. Active variants must not
load shared RTL from sibling target directories.

This removes the old dependency on a specially named canonical target that
owned every variant's sources. Target names can then change without renaming
RTL entities or the PyRogue device hierarchy. A broader `Dev/Bicep` naming
scheme was rejected because it added churn without fixing that dependency.

## Constraint selection

Each active target explicitly loads `WarmTdmCore.xdc` and exactly its own board
pinout (`ColumnFpgaBoard.xdc`, `ColumnFpgaBoardAwaXe.xdc`, or `RowFpgaBoard.xdc`).
Coordinator targets also explicitly load `WarmTdmCore_1g.xdc` or
`WarmTdmCore_10g.xdc` after the common XDC, matching `ETH_10G_G`.
Non-coordinator targets load neither Ethernet XDC. Keep each target's
constraint selection consistent with `RING_ADDR_0_G` and `ETH_10G_G` when
changing its generics. All constraint files remain managed XDC without Tcl
control flow.
Each target's `ruckus.tcl` must keep `loadConstraints -dir .../xdc` disabled:
loading the directory would combine incompatible board pinouts. Common RTL and
simulation directories can be loaded as VHDL 2008.

When moving sources, also check `firmware/simulations/*/ruckus.tcl`, release
image paths, and build hooks. Simulation targets were consumers of the old
target-local source paths too.

## Building and release coverage

Use **Vivado 2024.1**. Later versions have caused hold-time closure problems in
this project. From the repository root:

```bash
source /sdf/group/faders/tools/xilinx/2024.1/Vivado/2024.1/settings64.sh
make -C firmware/targets list
make -C firmware/targets ColumnFpgaBoard325Fp1G
```

The aggregate build defaults to `prom`; `SUBTARGET` selects another supported
make target. Build products are under the `firmware/build/` symlink, and final
images under each target's `images/` directory. Inspect that symlink directly
when locating logs.

`make all` builds every target but, under `-j`, a single failure is easy to lose
in interleaved output. For a parallel build with a clear pass/fail summary and
per-target logs, use `make report` (optionally `make report JOBS=N` to cap
concurrency): it delegates to `build_release.sh` over the aggregate target list,
keeps going past failures, and prints an `OK`/`FAILED` table under
`build_logs/<git-hash>/`. Each `FAILED` line is followed by the tail of that
target's log (the error itself; override the line count with `FAIL_TAIL=N`), plus
the full log path. It exits non-zero if any target failed.

The `warmTdm` release selects the six split `ColumnFpgaBoard325` targets
(`Fp`/`Int` × non-coord/`1G`/`10G`), `RowFpgaBoard160`, and `RowFpgaBoard325`.
`build_release.sh -r warmTdm --list` checks release resolution without building.
Catalog consistency and source-path checks do not establish synthesis or
timing closure. Current candidate build/resource obligations are on
[#70](https://github.com/slaclab/warm-tdm/issues/70), with context in the
[resource integration handoff](../../docs/plans/resource-integration/README.md).

## BICEP development targets

These opt-in targets use `XC7K325TFFG676-2`, 128 logical row slots and SPI-x1
256-Mbit PROM packaging. They are excluded from `make all`, `make report` and
release membership until qualification. List them with `make list-development`;
build one explicitly with `make ColumnBicepBoard325Int1G` (Vivado 2024.1).

| Target | RTL top | Role |
| --- | --- | --- |
| `ColumnBicepBoard325Int1G` | `ColumnBicepBoard` | Integer PID, 1G coordinator |
| `ColumnBicepBoard325Int` | `ColumnBicepBoard` | Integer PID, column follower |
| `RowBicepBoard325` | `RowBicepBoard` | Row follower |

Each top is a physical-interface wrapper around the shared board application,
with `BICEP_G=true` and all 11 rail-good inputs connected. Both column variants
use the same top and pinout, with `RING_ADDR_0_G` and `ETH_10G_G` selected in
the target Tcl. Only the coordinator loads the SFP0 serial-pin constraints,
following the existing column targets. Both wrappers expose only the active
PGP lane; the row wrapper omits SFP serial ports.
The column wrapper selects two slow-DAC chip selects through `FE_DAC_CHIPS_G`;
legacy column tops default to three. This establishes transport width only,
not BICEP channel allocation, reference configuration or startup sequencing.

Each target loads one complete board pinout plus `BicepCore.xdc`. Column targets
also load `BicepAdc.xdc`; the coordinator additionally loads `BicepCore_1g.xdc`
and the existing `WarmTdmCoreSfp.xdc` (SFP0 pins are unchanged). The BICEP
column top uses one-element SFP vectors when `RING_ADDR_0_G=true` and null
vectors when false, so followers have no SFP serial pads. The shared SFP XDC
accepts either the legacy scalar ports or the BICEP `[0]` ports. The BICEP
core timing files account for the `U_Application/` wrapper hierarchy; keep their
clock definitions consistent with the RTL when changing clock architecture.
Independent reference-clock families are separated; clocks derived from one
reference remain timed against each other. BICEP target message overrides retain
ruckus message settings but restore errors for missing I/O standards, pin
locations and configuration voltage. Pin provenance is in the
[October pin table](../../docs/reference/bicep-fpga-pins.csv).

**These are scaffolds, not hardware-loading candidates.** Fast-DAC SLEEP remains
HIGH, column slow-DAC RESET remains LOW and LDAC remains HIGH, and the existing
BICEP profile holds amplifier enables LOW. Row ADC power-down is HIGH; unused
LEMO outputs are LOW. The native timing RX P/N pins are AA4/AB4, carrying the
schematic's N/P nets. Both BICEP tops default `TIMING_RX_CLK_INVERT_G=true`,
which selects 180-degree receiver PLL outputs; see the
[clock convention](../FIRMWARE_GUIDE.md#bicep-timing-rx-clock-polarity). The current
row permutation is still legacy. Power-cycle initialization, monitor drivers,
front-end mapping and a BICEP Python board tree remain in the
[implementation plan](../../docs/plans/bicep-support/README.md). `AnaPwrStatus`
retains its existing enable-request meaning and does not indicate DAC readiness.

## Retired targets

`ColumnModule`, `ColumnModule0`, `RowModule`, `RowModule0`, and `RowModuleC00`
are retired, along with their `RowTb`/`StackTb` benches and exclusive support
modules. Use Git history for those sources and their matching dependencies.
The current `WarmTdmCore`/`WarmTdmCommon` names identify the former `*2`
implementations used by active boards, not the original legacy interfaces.
