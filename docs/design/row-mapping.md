# Row mapping: logical vs physical rows

System-level overview of how rows are addressed in Warm-TDM, and what the
`maxRows` / `rows` / `numRows` sizing parameters actually count. Written to
inform the deferred row-sizing work (see "Current state" below); reconstructed
by reading the RTL + firmware/python + software together.

## Two row spaces

- **Logical row** — a *time slot* in the TDM readout sequence. "Row 0, 1, …,
  N−1" as detectors are visited in time. This is the index the DSP, tuning
  algorithms, and data streams think in.
- **Physical row** — which actual **row-select DAC line** fires, encoded as
  `(rsBoard, rsAddr)` and optionally a chip-select `(csBoard, csAddr)`. This is
  the wire that turns on a SQUID-mux row. The physical hardware is fixed:
  32 row-selects per row board × the number of row boards.

**RowMap is the lookup table from logical → physical.** Logical row `i` (the
array position) maps to a packed physical row-select address.

## How the map is built (software)

`warm_tdm_api/_Group.py:_setRowMap` builds the RAM that the firmware consumes:

```python
ram = [0x8080 for x in range(self.config.maxRows)]   # 0x8080 = "row off"
for i, row in enumerate(value):                       # i = LOGICAL row index
    valueRs = (row['rsBoard'] << 5) | row['rsAddr']   # physical row-select
    valueCs = 0x80
    if 'csAddr' in row:
        valueCs = (row['csBoard'] << 5) | row['csAddr']
    ram[i] = valueCs << 8 | valueRs                   # logical i -> physical (cs,rs)
```

The convenience commands `RowMap1x32`, `RowMap6x10`, `RowMap8x10`, etc. on
`Group` just build different logical→physical `value` lists and push them through
`RowMap`. The list length = number of active logical rows.

## How the hardware uses it (RTL)

In `firmware/common/warm_tdm/rtl/RowDacDriver.vhd`:

- A `MAP_RAM` (AxiDualPortRam, depth `2**ROW_ADDR_BITS_G`) holds the
  logical→physical table written above.
- `stageNextRow` starts staging the current row's off value and next row's on
  value. The state machine uses `logicalRow` / `nextLogicalRow` as RAM indices,
  reads `mapRamOut`, and selects the physical row addresses in that entry.
  `rowStrobe` then clocks the staged DAC values onto the outputs.

So the MAP_RAM is *indexed by logical row* and *outputs physical address* — the
hardware embodiment of the same table `_setRowMap` builds.

After RowMap selects a physical RS number, `RowDacDriver.ROW_DAC_MAP_G`
translates that number to a carrier DAC channel. This is a board wiring detail,
independent of the detector's logical RowMap. `RowBoard` selects the table with
`rowDacChannels(BOARD_TYPE_G)` from `WarmTdmPkg`; direct driver instances default
to the original Rev1 table.

## Board wiring: physical RS to carrier DAC

Carrier channel numbers are SAFB0..7 = 0..7, SQ1FB0..7 = 8..15,
SQ1BIAS0..7 = 16..23 and AUX0..7 = 24..31.

| Physical RS | Rev1 | Bicep |
|---|---|---|
| 0..7 | AUX7, SQ1FB7, SQ1BIAS7, SAFB7, AUX6, SQ1FB6, SQ1BIAS6, SAFB6 | SAFB7..0 |
| 8..15 | Same bank order, channels 5 then 4 | SQ1FB7..0 |
| 16..23 | Same bank order, channels 3 then 2 | SQ1BIAS7..0 |
| 24..31 | Same bank order, channels 1 then 0 | AUX7..0 |

The constants `REV1_ROW_DAC_MAP_C` and `BICEP_ROW_DAC_MAP_C` encode these
permutations explicitly. The driver applies the selected table to ManualSet,
FasOn/FasOff writes in manual mode, ManualRowOn/Off and timed RowMap operations.
FasOn/FasOff remain indexed by physical RS number; RowMap remains indexed by
logical slot. Register addresses and Python interfaces are unchanged.
Initialization already visits all 32 carrier channels directly and writes
midscale, so it does not need a connector permutation.

### Bicep schematic trace (2026-12-02)

This mapping was checked against the FPGA carrier and new row front-end PDFs
identified by hash in the [schematic intake](../reference/bicep-schematic-intake.md).
Page numbers below are PDF page numbers:

- **Carrier p42, pp45–48:** four DAC banks, each containing four AD9767s.
  WRT/SEL index 0 controls bank channels 0/1, index 1 controls 2/3,
  index 2 controls 4/5 and index 3 controls 6/7. `BicepRowBoard` connects
  driver control slices 3:0, 7:4, 11:8 and 15:12 to SAFB, SQ1FB, SQ1BIAS
  and AUX respectively, with matching data buses.
- **Carrier p49, repeated DAC leaf sheets:** MODE is grounded; WRT drives
  WRT1 and SEL drives WRT2/IQSEL. Output 0 uses DAC port 1 (IOUT pins 46/45)
  and output 1 uses port 2 (pins 39/40). In interleaved mode IQSEL HIGH
  selects port 1 and LOW selects port 2, matching the driver's even/odd
  select polarity. See [AD9767 datasheet Rev. G, p25](https://www.analog.com/media/en/technical-documentation/data-sheets/ad9763_9765_9767.pdf).
- **Carrier p41 ↔ row p77:** matching connector pins preserve bank/channel
  numbering: SAFB uses B/C pins `9+4*n`, SQ1FB B/C `11+4*n`, SQ1BIAS
  F/G `9+4*n`, AUX F/G `11+4*n`, for channel `n=0..7`.
- **Row p81:** RS0..7 selects SAFB7..0, RS8..15 selects SQ1FB7..0,
  RS16..23 selects SQ1BIAS7..0, and RS24..31 selects AUX7..0.
  Pages 73/75 carry these indices through the board interconnect and output
  groups to the RS_P/N nets on the output connector (p80).

The [mapping regression](../../tests/warm_tdm/board_support/test_row_dac_mapping.py)
decodes WRT/SEL pins into bank/channel names independently of the RTL constants.
It covers all 32 outputs for both profiles, real AXI/CDC and RowMap/Fas RAMs,
logical slots 96..127, disabled/foreign-board entries, output inhibition and
reinitialization. The pin model checks staged writes and row-strobe updates;
it is not a complete AD9767 timing/analog model. Fresh Vivado 2024.1 builds and
connector-level hardware measurements remain required.

## What `maxRows` / `rows` / `numRows` count: LOGICAL rows

Every sizing parameter in the chain counts **maximum logical rows** (depth of
the readout sequence / number of time slots) — never physical hardware:

- `FastDacMem.Raw` (`numValues=rows`, `_FastDacDriver.py`) — one SQ1-FB (etc.)
  DAC setpoint **per logical row**.
- `PidDebugger` (`numRows`, `_PidDebugger.py`) — `numRows` per-logical-row debug
  sub-devices × 8 columns. **The dominant tree cost.**
- `MaxRows` variable = `config.maxRows` — reported max logical rows.
- `_setRowMap`'s `ram` list — indexed by logical row.
- RTL `ROW_ADDR_BITS_G` — logical address space width: `maxRows = 2**bits`
  (8 → 256 default; the `Rev1K160ColumnInt1G` target uses 5 → 32).

Physical addressing (`rsBoard`/`rsAddr`) is the *content/values* of the map,
never the *count*.

## The tree-size point

`maxRows` exists to let the rogue tree allocate **fewer per-row leaves** when a
system uses fewer logical rows. If you only need 80 rows, the SQ1-FB/Bias DAC
value arrays and the PidDebugger sub-devices only need to be 80 deep instead of
256 — a large saving (× columns × DAC drivers × boards, and PidDebugger creates
real sub-devices per row).

## The safety invariant

Because RowMap is logical→physical and indexed by logical row, shrinking
`maxRows` is safe **iff the readout sequence never defines more logical rows
than `maxRows`** (`len(RowMap)` / `RowReadoutOrder` ≤ `maxRows`). The physical
hardware is untouched; you are only declaring "this system uses at most N time
slots." Over-running (defining more logical rows than `maxRows`) is the failure
mode.

## Current state (cleanup-sw / PR #67) — partially wired

`maxRows` is **not** fully connected to tree sizing on this branch. Five things
all mean "max logical rows" but only some track `config.maxRows`:

### Two distinct quantities — do not conflate

- **`rowAddrBits`** = the deployed RTL generic `ROW_ADDR_BITS_G` (range 3..8).
  The firmware row RAMs are `2**rowAddrBits` deep. A property of the **bitfile**,
  not a software choice; software cannot read it back, so it must be told
  (`--rowAddrBits`, default 8 → depth 256; the `Rev1K160ColumnInt1G` target
  builds with 5 → depth 32).
- **`maxRows`** = how many row slots the **software** maps into Rogue variables
  and sizes the RowMap RAM for. Bounded by the hardware depth:
  `1 <= maxRows <= 2**rowAddrBits`. `GroupConfig` enforces this at construction.

| Thing | sizes to | notes |
|---|---|---|
| `AdcDsp` per-row arrays / `RowDacDriver.RowMap` (tree cost) | `rows` = `maxRows` | threaded via `HardwareGroup(maxRows=...)` ✅ |
| software RowMap `ram` list (`_Group.py`) | `config.maxRows` | ✅ |
| `MaxRows` variable | `config.maxRows` | ✅ |
| RTL `ROW_ADDR_BITS_G` (hardware depth) | `2**rowAddrBits` | 8→256 (5→32 for 160Coord); set via `--rowAddrBits` |

`maxRows` is threaded through `HardwareGroup` → `ColumnBoard`/`RowBoard`, so it
sizes the mapped Rogue variables (`AdcDsp` per-row state, `RowDacDriver.RowMap`)
as well as the display variable, the software RowMap RAM, and the GUI bounds. It
maps the first `maxRows` strided entries of the `2**rowAddrBits`-deep firmware
address space. It does **not** touch the RTL: `ROW_ADDR_BITS_G` remains a
build-time generic, and reconciling it (e.g. exposing it as a readback register
so software need not be told) is deferred to the FP-PID / row-sizing firmware
track.
</content>
