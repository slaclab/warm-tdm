# Software TES bias waveforms

`Group.TesBiasWaveformProcess` generates sine, square and ramp waveforms by writing
the TES bias vector from the server. There is one `TesBiasWaveformGenerator[i]`
per configured TES bias line, created before clients connect.

For example, using a connected Group:

```python
proc = group.TesBiasWaveformProcess
gen = proc.TesBiasWaveformGenerator[0]
gen.Mode.setDisp('Square')
gen.Frequency.set(1.0)        # waveform frequency, Hz
gen.TESBiasLow.set(0.0)      # microamps
gen.TESBiasHigh.set(25.0)    # microamps
proc.UpdateRate.set(100.0)   # host updates per second
proc.Start()
# Later:
proc.Stop()
```

Settings are sampled when the process starts. Stop and restart to apply changed
settings. Each line can use `None`, `Square`, `Sine`, `Ramp` or `OneRamp`; `None` holds that line's
original bias while other lines play. If all lines are `None`, or no bias lines
exist, the process returns without writing anything.

`UpdateRate` is a requested host update rate. It must be finite and positive;
waveform frequencies must be finite and nonnegative, and bias levels must be
finite. Zero waveform frequency produces a constant value: the midpoint for
sine and the low level for square. Ramps require positive frequency; their
duration is `1 / Frequency`. `RampUp=True` moves from low to high, otherwise
high to low. `Ramp` repeats; `OneRamp` holds its endpoint until Stop.
Fractional bias settings are supported.
The process warns once if writes fall more than one update interval behind.
Measure the sustainable rate on the actual host/link; it is not a hardware clock.

When every active generator is `OneRamp`, `CompletedRamps` increments once after
the final endpoint writes return. Compare the counter before and after Start;
sleeping for the requested duration alone cannot confirm completion. This is a
software acknowledgement, not an independent measurement of the DAC outputs.

By default, playback uses `Group.TesBias` and respects `ColEnableMask`.
`BypassColEnableMask=True` writes board-local `BiasCurrent` nodes for active
generators only, including disabled columns. Their original values are restored
independently on exit; generators in `None` mode are not written. The IV helpers
use this explicit selection behavior (see [operations API](operations-api.md)).

## Stop and error behavior

The process uses monotonic time and waits in intervals of at most 50 ms while
checking Stop. It checks again before issuing a waveform write. Stop no longer
waits for a whole update period; thread scheduling, an in-flight transaction and
the restoration writes still take their normal completion/timeout time.

Before playback it copies the original bias vector. Once any waveform write
has been attempted, it attempts to restore that entire vector (or the active
channels in bypass mode) on every exit,
including a normal Stop, a failed or partially completed write, or interruption.
Invalid settings are rejected before the first write.

If restoration fails, the process logs the failure and does not claim that the
outputs were restored. On normal Stop, the restoration exception is raised to
the process framework. If playback also failed, the original playback exception
is preserved and the restoration failure is logged separately. A successful
software write is not independent physical verification of the DAC outputs.

## Configuration and compatibility

The numeric mode mapping is:

| Value | Mode |
|---|---|
| 0 | None |
| 1 | Square |
| 2 | Sine |
| 3 | Ramp |
| 4 | OneRamp |

Saved configurations using `1 = Sine`, `2 = Square` must be updated to this
mapping. Use `Mode.setDisp()` with the mode name when writing scripts.

Use the current names below; legacy aliases are not installed:

| Earlier name | Current name |
|---|---|
| `SoftwareClock` | `UpdateRate` |
| `tesBiasWaveformGenerator[i]` | `TesBiasWaveformGenerator[i]` |
| `wfstep` Python helper | `wfsquare` |
| `BypassColTuneEnable` | `BypassColEnableMask` |

Update notebook references and saved configuration paths accordingly. Code
constructing `TesBiasWaveformProcess` directly must supply `config`; Group
passes it automatically. The generator tree is fixed from `config.numColumns`
at construction time.

## Validation

From the repository root, with NumPy installed:

```bash
python -m unittest discover -s software/tests -v
```

These regression tests use real NumPy calculations with fake device nodes and
a deterministic clock. They cover Stop, write/restore failures, invalid inputs,
multiple waveform modes, configuration sizing, timing-lag warnings and restart.
They do not exercise Rogue's process threads, transport, or physical outputs.
The same command runs in CI.

For the process/thread and client checks, activate a real Rogue environment and
run:

```bash
python software/tests/rogue_tes_bias_waveform_smoke.py
```

This test starts a localhost ZMQ server and client with 16 generators and a
simulated bias vector. It exercises Start/Stop/restart, partial-write and
restoration errors, client discovery, remote ramp-completion acknowledgement,
and YAML configuration migration. It
does not connect to boards or validate the full hardware Group tree. Allow
localhost sockets when running it in a sandbox. It runs separately from CI,
which does not install Rogue.

[Issue #55](https://github.com/slaclab/warm-tdm/issues/55) owns the acceptance
criteria, outstanding checks and candidate-specific test results. This includes
physical waveform shape, restoration and sustainable update rate. Consult the
issue for current hardware verification status.
