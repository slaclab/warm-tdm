# Firmware targets

Active targets are thin build configurations over shared board sources. The
release target catalog is [`../releases.yaml`](../releases.yaml); keep
the aggregate [Makefile](Makefile) aligned with it. Release procedure and branch
policy are in [`docs/RELEASE.md`](../../docs/RELEASE.md).

## Naming and source ownership

Names use `[Rev1|Bicep][K160|K325][Column|Row][FrontEnd][Int|Fp][1G|10G]`:
carrier, FPGA, daughter board, then firmware options.
Front-end, PID and Ethernet fields appear where applicable:

- `Rev1` names the original FPGA carrier; `Bicep` names the BICEP carrier.
  A future `Rev2` will have its own explicit profile; it is not an alias for Bicep.
- `K160` and `K325` identify XC7K160T and XC7K325T Kintex-7 parts. The `K`
  separates the carrier revision from the FPGA size without punctuation.
- `Column` and `Row` identify the daughter-board role.
- `AwaXe` identifies the front end.
- `Int`/`Fp` identify integer/floating-point PID on column targets. Row targets
  omit this field. The AwaXe application uses integer PID.
- The Ethernet suffix is also the coordinator marker:
  `1G`/`10G` = coordinator (`RING_ADDR_0_G=true`),
  while a bare name (no Ethernet suffix) = non-coordinator (`RING_ADDR_0_G=false`).
  Non-coordinators carry no Ethernet: `PgpEthCore` gates the Ethernet core on ring
  address zero (`GEN_ETH`), so `RING_ADDR_0_G=false` ties off the Ethernet
  interfaces and instantiates no core.
- No target uses a separate `Coord` marker. For example, `Rev1K160Row1G` is a
  row coordinator and `Rev1K160Row` is a row follower.

Board-specific RTL wrappers, Python board devices and pinout files use family,
daughter-board role, optional front-end variant, then `Board`, for example
`BicepColumnBoard` or `Rev1ColumnAwaXeBoard`. The suffix distinguishes a complete
board from a front-end model such as `BicepColumnFeb`. Build targets omit `Board`
and add the FPGA and firmware options. Shared application entities remain
`ColumnBoard` and `RowBoard` because they support multiple board families.

Each split `Rev1K325Column` target's `ruckus.tcl` is self-contained: it sets its own
generics (including `USE_FLOAT_PID_G`) and loads its own constraints directly. The
`Fp`/`Int` siblings differ only in `USE_FLOAT_PID_G`. The `1G`/`10G`/bare
variants also differ in row depth, RSSI window and optional DSP features; do not
infer those settings from the Ethernet suffix. Keep matching PID siblings in
sync when editing shared generics.

## Row depth and software settings

Row depth is the effective `ROW_ADDR_BITS_G`: the top entity's default unless
its target Tcl overrides it. The catalog below is checked against the executed
loaders and RTL defaults. All shared board tops currently default to 7 bits;
several Rev1 targets override that with 6. FPGA size alone does not determine
row depth.

The CLI, `GroupConfig` and hardware device constructors default to 7 bits and
128 slots, matching the board-top defaults. For a 64-slot target, supply both
`--rowAddrBits 6` and `--maxRows 64` (or a smaller extent). For example:

```bash
python software/scripts/warmTdmServer.py --ip <board-ip> --rowAddrBits 6 --maxRows 64
```

That row-depth setting matches `Rev1K160ColumnInt1G`; board/front-end and PID
selection are separate. `--maxRows` may be smaller than the hardware capacity.
For a group of images with different depths, use no more slots than the smallest
capacity. `--simManifest` instead supplies the simulation's configured row width
and defaults `maxRows` to that width's full depth. Custom simulation settings
are independent of hardware target defaults.

| Target | RTL top | Row-address bits | Logical row slots |
|---|---|---|---|
| `Rev1K160ColumnFp` | `ColumnBoard` | 7 | 128 |
| `Rev1K160ColumnInt1G` | `ColumnBoard` | 6 | 64 |
| `Rev1K325ColumnFp` | `ColumnBoard` | 6 | 64 |
| `Rev1K325ColumnInt` | `ColumnBoard` | 6 | 64 |
| `Rev1K325ColumnFp1G` | `ColumnBoard` | 6 | 64 |
| `Rev1K325ColumnInt1G` | `ColumnBoard` | 6 | 64 |
| `Rev1K325ColumnFp10G` | `ColumnBoard` | 7 | 128 |
| `Rev1K325ColumnInt10G` | `ColumnBoard` | 7 | 128 |
| `Rev1K325ColumnAwaXeInt10G` | `Rev1ColumnAwaXeBoard` | 7 | 128 |
| `Rev1K160Row` | `RowBoard` | 7 | 128 |
| `Rev1K160Row1G` | `RowBoard` | 7 | 128 |
| `Rev1K325Row` | `RowBoard` | 7 | 128 |

The board tops live in `../common/warm_tdm/rtl/`, board simulation sources in
`../common/warm_tdm/sim/`, and pinouts in `../common/warm_tdm/xdc/`. Targets
select a top, generics, constraints, and build hooks. Active variants must not
load shared RTL from sibling target directories.

This removes the old dependency on a specially named canonical target that
owned every variant's sources. Target names can then change without renaming
RTL entities or the PyRogue device hierarchy. The original `ColumnFpgaBoard*` and
`RowFpgaBoard*` target directories are now `Rev1K*Column*` and `Rev1K*Row*`; Bicep
targets are `BicepK*Column*` and `BicepK*Row*`. Build commands and release image names
use these new names. The 160T column follower is `Rev1K160ColumnFp`, while its
coordinator is `Rev1K160ColumnInt1G`, preserving their existing PID selections.
The shared applications are `ColumnBoard` and `RowBoard`;
Rev1 targets inherit the typed `BOARD_TYPE_G := REV1_C` RTL default, and Bicep
wrappers select `BICEP_C` in VHDL. Do not override this enum through Vivado's Tcl
`generic` property: Vivado 2024.1 interprets `REV1_C` as a 48-bit string and fails
top-level elaboration with a width mismatch.
This changes neither the internal instance hierarchy nor register offsets.

## Constraint selection

Each active target explicitly loads `WarmTdmCore.xdc` and exactly its own board
pinout (`Rev1ColumnBoard.xdc`, `Rev1ColumnAwaXeBoard.xdc`, or `Rev1RowBoard.xdc`).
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

Column target simulation hooks select `Rev1ColumnBoardTb`, the standalone
Rev1 column assembly with a resistive load. Its fixture defaults are independent
of the synthesis target's generics. For configured row/column groups, use
[`WarmTdmSystemSim`](../simulations/WarmTdmSystemSim/README_cosim.md).
There is no standalone row testbench; row targets do not select a simulation top.

## Building and release coverage

Use **Vivado 2024.1**. Later versions have caused hold-time closure problems in
this project. From the repository root:

```bash
source /sdf/group/faders/tools/xilinx/2024.1/Vivado/2024.1/settings64.sh
make -C firmware/targets list
make -C firmware/targets Rev1K325ColumnFp1G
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

The `warmTdm` release selects the six split `Rev1K325Column` targets
(`Fp`/`Int` × non-coord/`1G`/`10G`), `Rev1K160Row`, and `Rev1K325Row`.
`build_release.sh -r warmTdm --list` checks release resolution without building.
Catalog consistency and source-path checks do not establish synthesis or
timing closure. Current candidate build/resource obligations are on
[#70](https://github.com/slaclab/warm-tdm/issues/70), with context in the
[resource integration handoff](../../docs/plans/resource-integration/README.md).

## BICEP development targets

These opt-in targets use `XC7K325TFFG676-2`, 128 logical row slots and SPI-x1
256-Mbit PROM packaging. They are excluded from `make all`, `make report` and
release membership until qualification. List them with `make list-development`;
build one explicitly with `make BicepK325ColumnInt1G` (Vivado 2024.1).

| Target | RTL top | Role | Row-address bits | Logical row slots |
| --- | --- | --- | --- | --- |
| `BicepK325ColumnInt1G` | `BicepColumnBoard` | Integer PID, 1G coordinator | 7 | 128 |
| `BicepK325ColumnInt` | `BicepColumnBoard` | Integer PID, column follower | 7 | 128 |
| `BicepK325Row` | `BicepRowBoard` | Row follower | 7 | 128 |

Each top is a physical-interface wrapper around the shared board application,
with `BOARD_TYPE_G=BICEP_C` and all 11 rail-good inputs connected. Both column variants
use the same top and pinout, with `RING_ADDR_0_G` and `ETH_10G_G` selected in
the target Tcl. Only the coordinator loads the SFP0 serial-pin constraints,
following the existing column targets. Both wrappers expose only the active
PGP lane; the row wrapper omits SFP serial ports.
The column wrapper selects two slow-DAC chip selects through `FE_DAC_CHIPS_G`;
legacy column tops default to three. Automatic initialization selects external
references and zeros both devices. The Python column profile maps SYNC0 to slow
SQ1 bias P/N and SYNC1 to SA bias/offset.

Each target loads one complete board pinout plus `BicepCore.xdc`. Column targets
also load `BicepAdc.xdc`; the coordinator additionally loads `BicepCore_1g.xdc`
and the existing `WarmTdmCoreSfp.xdc` (SFP0 pins are unchanged). The BICEP
column top uses one-element SFP vectors when `RING_ADDR_0_G=true` and null
vectors when false, so followers have no SFP serial pads. The shared SFP XDC
accepts either the legacy scalar ports or the BICEP `[0]` ports. The BICEP
core timing files account for the `U_Application/` wrapper hierarchy; keep their
clock definitions consistent with the RTL when changing clock architecture.
Clock-domain boundaries use asynchronous groups in those XDC files and SURF
synchronization modules in RTL. Fresh Vivado CDC review and qualification of
ignored XPM Gray-counter bounds remain required. BICEP target message overrides retain
ruckus message settings but restore errors for missing I/O standards, pin
locations and configuration voltage. Pin provenance is in the
[October pin table](../../docs/reference/bicep-fpga-pins.csv).

**These are development targets, not qualified hardware-loading candidates.**
Fast-DAC SLEEP and amplifier inhibits now depend on rail-qualified initialization
and a separate explicit output enable. Requesting analog power starts automatic
DAC programming; the column slow-DAC resets are released for that sequence.
See the [startup/register contract](../FIRMWARE_GUIDE.md#bicep-dac-startup).
Row ADC power-down remains HIGH and unused LEMO outputs LOW. Native timing RX
pins AA4/AB4 carry reversed schematic N/P nets; both BICEP tops select 180-degree
receiver PLL outputs. The row target selects the schematic-derived Bicep
[output permutation](../../docs/design/row-mapping.md#board-wiring-physical-rs-to-carrier-dac),
with local coverage of all 32 outputs. The column now has a Bicep Python profile
with slow-DAC/TES mapping and nominal analog conversions. `BicepRowBoard` and
`BicepRowFeb` provide the row Python tree and nominal conversions. Fresh Vivado,
top-level Bicep co-simulation and bench qualification remain in the
[implementation plan](../../docs/plans/bicep-support/README.md).
`AnaPwrStatus` retains its enable-output meaning and does not indicate DAC readiness.

## Retired targets

`ColumnModule`, `ColumnModule0`, `RowModule`, `RowModule0`, and `RowModuleC00`
are retired, along with their `RowTb`/`StackTb` benches and exclusive support
modules. Use Git history for those sources and their matching dependencies.
The current `WarmTdmCore`/`WarmTdmCommon` names identify the former `*2`
implementations used by active boards, not the original legacy interfaces.
