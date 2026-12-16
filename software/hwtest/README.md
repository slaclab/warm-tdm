# Hardware-test helper scripts

Runnable bench scripts automate the software-observable portions of issue
acceptance: register reads, file comparisons and explicit pass/fail checks.
The owning issue holds the remaining checklist and test results. Reusable setup
instructions live on the [Hardware Verification wiki](https://github.com/slaclab/warm-tdm/wiki/Hardware-Verification).
Physical measurements and real-link tests remain manual acceptance steps.

The WarmTdmSystemSim/VCS cosimulation checks (VirtualClient against `warmTdmServer --sim`)
now live in [`software/cosim/`](../cosim/README_cosim.md); this directory keeps
the physical-bench scripts and the two dual-purpose scripts that run on cosim or
hardware (`verify_frame_header.py`, `reproduce_readall_lockup.py`).

## Scripts

| Script | Owning issue | What it checks automatically | Still manual |
|---|---|---|---|
| `verify_dead_masks.py` | [#60](https://github.com/slaclab/warm-tdm/issues/60) | Masked channels are exactly the channels that drop out of the stream file | — (fully software) |
| `check_link_health.py` | [#50](https://github.com/slaclab/warm-tdm/issues/50) | HOST-side RSSI/UDP link counters (host ↔ coordinator Ethernet); baseline + poll-for-deltas | inducing a real fiber fault |
| `pgp_link_health.py` | — (bring-up diagnostic) | FPGA-side `Pgp2bAxi` PGP-ring link-ready flags, `RxRemLinkReadyCount` (flap detector) and Rx/Tx clock-freq monitors on the coordinator; one-shot or `--watch` | correlating a failed vs good power-up on the bench |
| `verify_stop_and_zero.py` | [#86](https://github.com/slaclab/warm-tdm/issues/86) | Complete finite nonzero → confirmed mux run → stopped/zero fast-DAC readbacks across N cycles | load-board DMM confirmation |
| `verify_frame_header.py` | #82 | End-to-end frame identity and decoding (hardware or cosim) | Loaded image/fixture provenance |
| `reproduce_readall_lockup.py` | Register-timeout investigation | Targeted SRP/ReadAll reproducer (hardware or cosim) | Physical transport interpretation |
| [`rssi_loopback.py`](rssi_loopback.py) | [BICEP RX stress plan](../../docs/plans/register-timeout/hardware-handoff/README.md#bicep-rx-stress-plan) | Direct Rogue PRBS echo on either or both RSSI ports, optional receiver pauses | Capture analysis and A/B firmware comparison |

## Running

Run `rssi_loopback.py` with **exclusive board access and no server**. It
opens its own RSSI connections. Use the linked procedure for the watchdog,
traffic matrix and separate register probes.

Start a `warmTdmServer` (real hardware or `--emulate` for a smoke test — note
emulate does **not** exercise the analog path, so a `PASS` in emulate only means
the script and register plumbing work, not that the hardware behaves). Then:

```bash
conda activate warm-tdm-r615
cd software/hwtest
python verify_dead_masks.py     --host localhost --port 9099 --cols c4r3,c4r19,c5r58
python check_link_health.py     --host localhost --port 9099 --seconds 30
python verify_stop_and_zero.py  --host localhost --port 9099 --cycles 5
```

All three share the connection flags `--host` (default `localhost`) and `--port`
(default `9099`) and connect via `warm_tdm_api.operations.connect`. Each exits
non-zero on `FAIL` so they can be chained or run under CI against a live rig.

Every run prints the firmware build stamps + git hashes (via
`ops.print_hardware()`) so a result is pinned to a specific firmware/software
version. Add the software commit, tool versions, configuration and outcome to a
result comment on the owning issue; do not duplicate a status record on the wiki.

`verify_stop_and_zero.py` requires one column board and one row board for its
normal acceptance path. It programs nonzero per-row currents with PID disabled,
verifies every output at idle and during a confirmed run, then requires complete
zero readbacks after timing stops. It restores saved per-row current settings
and attempts stop/zero on failure; timing is left stopped and PID disabled.
`--skip-cols` is diagnostic-only. A missing/non-finite readback or zero-only
baseline fails the test. MemEmulate does not run the DAC FSM and is not expected
to pass this sequence; use WarmTdmSystemSim cosimulation or hardware and record which.
The `--diagnose` matrix explains override behavior; it is not the full acceptance
sequence. Scope/DMM measurements remain on #86.
