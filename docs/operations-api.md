# The `warm_tdm_api.operations` API

`warm_tdm_api.operations` (imported as `ops`) is the **client-side operational
layer** for running a Warm-TDM Group: session/board management, hardware setup,
data acquisition, tuning, stream reading, and offline analysis/plotting. It drives
the Rogue tree remotely and is deliberately kept separate from the pyrogue-tree
device modules (`_Group`, `_SaTune`, …).

This page is the how-to-use reference. Two companion documents cover the pieces
this one only points at:

- **[`docs/design/muxed-run-bringup.md`](design/muxed-run-bringup.md)** — the
  *why*: the three configuration layers (enabled set / tune point / run settings),
  their ordering, and the planned tune-point save/restore.
- **[`software/jupyter/operations_template.py`](../software/jupyter/operations_template.py)**
  — a worked, runnable end-to-end workflow on this API (jupytext `.py` source of
  truth + generated `.ipynb`).

## Getting started

`operations` is **not** auto-imported by `warm_tdm_api` (that keeps
matplotlib/scipy off the server import path). Import it explicitly:

```python
import warm_tdm_api.operations as ops
```

### Connect

Hardware-coupled operations live on a `Session` — an explicit handle bound to one
`Group`. `connect()` builds a client to a running `warmTdmServer`, wraps its
`Group` in a `Session`, and caches that as the process-wide default:

```python
sess = ops.connect(host="localhost", port=9099)   # returns the default Session
```

Because a default is now cached, the free-function shims call it without a
`session.` prefix — convenient at a notebook prompt:

```python
ops.status()          # same as sess.status()
ops.take_raw(0)        # same as sess.take_raw(0)
```

If you already have a connected client (e.g. a `VirtualClient`), use
`ops.use(client)` instead of `connect()`. **Scripts and tests should prefer an
explicit `Session`** — construct `ops.Session(client.root.Group)` and call methods
on it directly, rather than relying on the global default.

### The Session model

A `Session` binds to **one `Group` node**, not the client's global `root.Group`.
That is deliberate: the Group is the topology unit, and binding per-Group is the
seam a future multi-Group `Instrument` needs (one Session per Group). Per-Group
topology — channels-per-board, board maps — is **derived from the bound Group**,
never hardcoded, so a differently-shaped Group works without code changes. The one
fixed convention is that the timing coordinator is always `ColumnBoard[0]`.

The client/server seam is unchanged: `warmTdmServer` owns the real
`GroupRoot` + ZMQ server; a `VirtualClient` mirrors that tree over ZMQ, and the
Session drives the mirror.

## The operator arc

The API is organized around the end-to-end operator workflow. It maps onto the
three configuration layers from
[`muxed-run-bringup.md`](design/muxed-run-bringup.md):

```
connect ─► status ─► (A) enabled set ─► (B) tune ─► (C) setup_mux ─► take_data ─► analyze
                     ColEnableMask      sa_offset    run settings    acquire      plot_stream_data
                     RowMap/order       sa_tune      + PID enable
                                        sq1_tune
```

- **A — enabled set (the anchor):** which columns/rows participate
  (`group.ColEnableMask`, the row map/order). Set it first; B and C are meaningful
  only relative to it.
- **B — tune point:** the servo setpoints a tune produces. Driven by the tuning
  wrappers (`sa_offset`, `sa_tune`, `sq1_tune`).
- **C — run settings:** how the muxed run is clocked and servoed
  (`setup_mux` — timing, sample window, PID enable).

See [`operations_template.py`](../software/jupyter/operations_template.py) for the
full sequence with real parameters.

## API reference

`sess.` methods and the matching `ops.` shims are interchangeable once a default
Session exists (`ops.foo(...)` delegates to `sess.foo(...)`).

### Session & connection

| Call | What it does |
|---|---|
| `ops.connect(host, port, path=…, group='Group')` | Build a `VirtualClient`, wrap its Group, cache as default. Returns the `Session`. |
| `ops.use(client, path=…, group='Group')` | Wrap an already-connected client's Group, cache as default. |
| `ops.Session(group_node, output=…)` | Construct an explicit Session (preferred in scripts/tests). |
| `ops.get_default_session()` / `ops.set_default_session(s)` | Read / set the cached default. |
| `sess.new_session(base=…)` | Start a fresh timestamped output directory. |

`OutputDir` owns the `<base>/<YYYYMMDD>/<ctime>/` data directory and falls back to
a local `data` dir then `$HOME` if the requested base is not writable.

### Hardware info & setup

| Call | What it does |
|---|---|
| `sess.status()` | One-shot instrument-state summary (board counts, run/MUX mode, tune-enabled columns, output dir). Read-only; returns a dict. |
| `sess.print_hardware()` | Firmware/build info (BuildStamp, DeviceDna, GitHash, ImageName) per board. |
| `sess.setup_mux(num_pts, sample_end_offset, sample_num, …, enable_pid, enable_pid_debug)` | Configure coordinator timing and all row drivers; apply PID/debug enables and desired row masks across every column board. Deselected columns have PID/debug disabled. |
| `sess.set_pid(p=None, i=None, d=None, cols=None, debug=None)` | Set sample-count-normalized gains for enabled columns, or explicit global column indices. Optional debug changes reach each column's board. |
| `sess.set_cryo_resistance(Rcryo_Ohm)` | Set the cryostat roundtrip cable resistance on every board's analog-front-end amp model. |
| `sess.set_ps_synch(mode)` / `sess.check_ps_synch()` | Set / read the board power-supply synchronization state. |
| `sess.disable_leds()` | Turn off the status-blink LEDs on all boards. |
| `sess.apply_dead_masks(dead_masks)` | Write `{global_col: mask}` to each board-local `AdcDsp[chan].RowEnableMask`, including deselected columns, then cache successful writes in `Group.RowEnableMasks`. `setup_mux` reapplies that desired state. |
| `sess.save_config()` / `sess.load_config(path)` | Save / restore all RW+WO variables (a recallable config YAML). |
| `sess.save_state()` | Save the full system state (adds RO) — a complete snapshot. |
| `sess.stop_and_zero()` | Best-effort return to a safe baseline (see the caveat below). |

Several of these setup helpers now delegate to a `Group` variable that owns the
broadcast (cable resistance, power-supply sync, LED enable, dead masks); the
`ops.*` call sites are unchanged. Graduating more of them onto `Group` is tracked
in **Issue #83 (graduate operations helpers onto Group)**.

### Tuning wrappers

Each Warm-TDM tuning algorithm is a `pr.Process` on `Group` with a uniform
`Start`/`Stop`/`Running`/`Progress`/`Message` interface. `run_process` replaces the
old hand-rolled `proc.Start(); while proc.Running.get(): …` idiom — it applies
parameters, starts the process, blocks (with an optional timeout), surfaces the
result `Message`, and returns the process's output variable.

| Call | What it does |
|---|---|
| `sess.run_process(name, block=True, timeout_sec=None, **params)` | Configure, start, and optionally block on any Group `pr.Process` by node name. |
| `sess.sa_offset(**params)` | SA offset determination (`SaOffsetProcess`). |
| `sess.sa_tune(**params)` | SA amplifier tuning (`SaTuneProcess`), e.g. `sa_tune(SaBiasNumSteps=5)`. |
| `sess.sq1_tune(**params)` | First-stage SQUID tuning (`Sq1TuneProcess`); enables a detailed DEBUG trace for every run. |
| `sess.fas_tune(**params)` | Physical-line FAS tuning (`FasTuneProcess`); seeds the stopped-timing force-current path from each row's SA-tuned `SaFbCurrent`, then temporarily applies `Sq1BiasCurrent` (40 uA by default) to enabled columns. Disabled columns are omitted from the curves. `FasMinimumTolerance` selects the center of a contiguous flat minimum; pass `SetAfterFinish=True` to program the fitted `FasOn` currents. |

A blocking timeout or Ctrl-C requests `Stop()` before raising `TimeoutError` or
`KeyboardInterrupt`. Cleanup also attempts Stop after a Start/transport failure;
a failed Stop is logged without masking the original exception. The timeout
uses monotonic time and bounds the wait, not the cooperative Stop/transport
cleanup duration. `block=False` starts without waiting or applying the timeout.
An already-running process is rejected before settings are changed. A process
that reports an error raises `RuntimeError` instead of returning stale output.

### Data acquisition

| Call | What it does |
|---|---|
| `sess.take_raw(col, …, timeout_sec=30.0)` | Capture one raw waveform for a single column; returns the saved path. Raises `TimeoutError` if no file appears. |
| `sess.multi_raw(col, nraw, …)` | Capture `nraw` waveforms into a `raw_<ctime>/` dir; returns a text index file. |
| `sess.take_data(acq_time_sec, start_delay_sec=1.0)` | Open the `DataWriter`, acquire for `acq_time_sec`, then close. Starts the run if stopped; attempts writer close and owned-run stop independently, including startup/file errors and interrupts. |
| `sess.take_IV_curve(cols, start=10, stop=0, step=1, …)` | Stepped IV capture; positive step descends, negative step ascends. Returns the `.dat` path. |
| `sess.take_IV_curve_2(cols, start=10, stop=0, ramp_duration_sec=1, …)` | Software IV ramp; waits for the server's endpoint acknowledgement. Returns the `.dat` path. |

`take_data` refuses to take over an already-open writer. It closes a writer
once Open has been attempted (including a partial Open failure), and stops only
a run it attempted to start. A close failure cannot skip timing cleanup. Cleanup
failures are logged and raised; an original acquisition/interrupt exception is
preserved when cleanup also fails. A pre-existing run is left running.

`take_raw` uses millisecond filenames during capture and restores the receiver's
timestamp setting afterward. It refuses an already-active `SaveData` capture.
Timeouts use monotonic time; trigger errors and interrupts disable saving.

#### IV capture

The IV capture helpers in `operations` support one column board at index 0
(eight physical channels), with the existing row board and legacy readout format. Set up the
timing, mux, PID and detector operating point before invoking capture.

Both IV helpers drive every explicitly selected `cols` entry, even when excluded
by `ColEnableMask`. Currents are uA; durations are seconds. The default TES kick
uses `kick=500`, `kick_t=2`, `kick_wait=120`; choose these parameters
for the detector before running. Stepped capture includes optional marker pulses
(`square_wave_on`, `sw_scale`, `sw_len`). The ramp helper uses
`TesBiasWaveformProcess.UpdateRate` and temporarily configures selected generators
as `OneRamp`. `readback_cols` defaults to the driven channels and can select a
different set of cached bias observations.

The server exposes `HardwareGroup.TesBiasRecorder[0]`, a PyRogue DataReceiver
with `Columns`, `Start`, `Stop`, `Recording`, `RecordCount`, `ErrorCount` and
`LastError`. Session configures its channel selection, opens the file, then
starts recording. It checks recorder status during the sweep and stops recording
before closing the file. Recording errors or a capture with no metadata raise
an acquisition error and trigger cleanup. `Stop` waits for the active callback;
it does not drain queued detector frames. The inherited receive counters and
`RxEnable` remain available for diagnostics.

On success selected biases remain at `stop`. On interruption or failure, cleanup
attempts to restore their original values, disable IV metadata, close the writer,
restore waveform settings and stop only a timing run started by the helper.
Cleanup steps are independent and failures are reported. An already-open writer,
running waveform or enabled IV recorder is rejected. Avoid concurrent commands
to these resources during capture.

The `.dat` contains readout plus channel-10 metadata. A sibling `_IV_log.json`
records acquisition parameters. Bias observations come from the **host cache
when frames arrive**, after buffering; they do not measure acquisition-time TES
current. No upstream FIFO drain or interpolation is assumed at the ends of a capture. See the
[file format](../firmware/common/DataChannelization.md#iv-metadata)
for matching rules and the single-board limitation.

Original UIUC files can be loaded with `StreamData(path)`. Use
`sd.iv_bias[col][row]` for sample-aligned channel observations. New files leave
unobserved channels as NaN and expose the selected median separately in
`sd.iv_reference_bias[col][row]`. Choose `bias_source='reference'` when plotting
against that reference. Unversioned and version-1 files retain their legacy
median fallback. `sd.tes_biases` is a compatibility view of the per-frame median
and need not have the same length as a detector channel.
Missing observations remain NaN. `ops.plot_IV_data('c0r0',
stream_data_id=path)` returns `(results, stream_data)` and plots response in nA
against bias in uA; returned response arrays are in pA.

The focused software checks run with `python -m unittest discover -s
software/tests -p 'test_uiuc_iv.py' -v` (plot checks require Matplotlib and
SciPy). In a Rogue environment, `python software/tests/rogue_uiuc_iv_smoke.py`
exercises actual stream transport, file writing and reading, remote device
controls, and stopping during a callback using synthetic readout frames. It
starts a localhost ZMQ server; allow loopback sockets when running in a sandbox.
Neither test connects to boards. The separate waveform runtime
checks are described in [TES bias waveforms](tes-bias-waveform.md#validation).

### Offline analysis & plotting

| Call | What it does |
|---|---|
| `ops.plot_stream_data(channels, stream_data_id=…)` | Plot time-domain + amplitude spectral density for the readout stream. Accepts a `StreamData`, a file path (first-class), or `-1` for the most recent capture. |
| `ops.analyze_pair(ch_a, ch_b, …, do_fit=…)` | Compare two channels with an optional noise-model fit. |
| `ops.plot_sq1curves(sq1_out, cols=…, rows=…)` | Plot SQ1 V/φ curves from an `sq1_tune` output. |
| `ops.plot_IV_data(channels, stream_data_id=…, bias_source='channel')` | Plot sample-aligned channel bias versus detector response; use `'reference'` for the selected median. Accepts legacy and current metadata. |
| `ops.func_step_stitch(data, step=1000, …)` | Return a copy with discontinuities removed for display; threshold uses input units. |
| `ops.plot_pid_debug(channels, field=…, pid_data_id=…)` | Plot the per-(col,row) PID-debug stream (only populated when `PidDebugEnable` was set). |
| `ops.get_mean_raw_asd(col, idxpath=…)` | Mean ASD across a `multi_raw` capture set. |
| `ops.compute_asd(...)`, `ops.channel_timeseries(...)` | Shared spectral / timeseries primitives. |

Calibration (sample rate `fs`, SQ1FB→pA scale) is **derived automatically** from
each file's embedded Rogue config channel; pass explicit overrides if you need
them.

`plot_stream_data` and `plot_IV_data` accept `step_stitch=True` and
`fix_step_size` (pA). Stitching affects the displayed `y_display`; raw `y`,
centered `y_ms` and ASD calculations remain unchanged. It is a visual correction,
not a calibration. `plot_sq1curves` accepts `row_names`, `compact_plot=True`
(four columns, as many rows as needed), and optional `figname` for saving PNGs.

### Channel helpers, unit conversions, data containers

Pure (no-hardware) helpers:

- **Channels** (`channels.py`): `get_row_col`, `make_dead_masks`,
  `write_dead_masks`, `read_dead_masks` — addressing, identifiers, dead-row masks.
- **Unit conversions** (`unit_conversions.py`): `derive_fs`, `derive_sq1fb_to_pA`,
  `resolve_fs`, `resolve_sq1fb_to_pA`, plus `DEFAULT_FS` / `DEFAULT_SQ1FB_TO_PA`
  fallbacks.
- **Data containers**: `StreamData` (readout stream) and `PidDebugData`
  (PID-debug stream); `StreamReader` decodes all channels of a `.dat` file in one
  pass (readout, PID-debug, and the embedded config).

## `stop_and_zero` is best-effort, not an interlock

`stop_and_zero()` ends any active run, drops to manual timing, and zeros the
column outputs — the fast-DAC force outputs with **read-back verification and
bounded retry** (via `DacCurrentNow`), the slow bias/offset outputs with a single
write. Both paths address board-local outputs, so `ColEnableMask` does not
exclude deselected columns from zeroing. Row DACs are currently left untouched.

`DacCurrentNow.get()` refreshes the underlying raw register in the driver;
callers do not need a separate `DacRawNow.get()`. Use `.value()` or
`.get(read=False)` when a cached current is wanted.

It is **not** a hardware safety interlock. It works around the FastDacDriver
override one-shot race (**Issue #86**) in software, and gives real confirmation the
fast DAC readbacks reached zero. Every expected board/channel must provide a
fresh finite reading; missing, failed or NaN reads cannot verify. `set_force`
returns `(converged, residual)`; NaN residuals identify unreadable channels.
Targets must be finite and cover the full vector before any writes occur.

`stop_and_zero` attempts the remaining outputs even if one fails. It returns
`True` only when timing stop, fast-DAC verification and slow-output writes all
succeed; otherwise it logs failures and returns `False`. It does not independently
measure physical outputs or verify slow-output readback. The underlying
firmware fix (a pending-latch in `FastDacDriver`) is written up in
[`docs/design/fastdac-override-race.md`](design/fastdac-override-race.md).

## Local regression checks

With NumPy installed, run the focused failure-path and helper checks:

```bash
python -m unittest discover -s software/tests -v
```

For actual Rogue process threads, client calls and stream-file I/O, activate a
Rogue/Warm-TDM environment with the software, firmware and SURF Python paths:

```bash
python software/tests/rogue_operations_smoke.py
python software/tests/rogue_ops_setup_smoke.py
```

The first uses a synthetic instrument, real localhost ZMQ and real file I/O.
It covers direct/client Session calls, timeouts/interrupts, acquisition ownership,
force-readback failures and file-derived readout/PID-debug/calibration decoding.
It does not run the FPGA state machines or measure physical DAC outputs. Record
candidate results and the outstanding GroupTb/bench checks on #68.

The second builds a two-column-board production tree in MemEmulate. It exercises
direct and VirtualClient setup, normalized gains, deselection, full-width row
masks, and slow-output zeroing with every column disabled. Fast-DAC verification
is stubbed only in the slow-output test because MemEmulate does not execute that
FSM; the test checks fresh slow-DAC register readbacks, not physical outputs.

`PromLoader --reload` programs the selected PROM and then reloads its sibling
FPGA; `--reload-only` skips programming. The flags are mutually exclusive,
unknown flags and out-of-range selections fail, and reloading all boards keeps
the coordinator until last. Fake-board command tests check selection and order;
actual image/reconnection acceptance remains on #68.

## See also

- [`software/SOFTWARE_GUIDE.md`](../software/SOFTWARE_GUIDE.md) — package structure,
  device-tree hierarchy, tuning processes, data streaming.
- [`docs/design/row-mapping.md`](design/row-mapping.md) — logical/physical row
  addressing.
- [`firmware/common/DataChannelization.md`](../firmware/common/DataChannelization.md)
  — the end-to-end data path and channel scheme.
