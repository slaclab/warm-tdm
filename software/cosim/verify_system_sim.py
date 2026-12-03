#!/usr/bin/env python3
#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
"""Operate a running WarmTdmSystemSim through Rogue and retain model evidence.

This owns its Rogue tree; do not also start warmTdmServer.py on these endpoints.
Vendor simulations can take minutes per simulated millisecond. --timeout is
wall time; model settling/fault durations use the simulator's tick counter.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'software/python'))
from warm_tdm_sim.client import read_manifest


def wait_for(predicate, description, timeout):
    deadline = time.monotonic()+timeout
    while not predicate():
        if time.monotonic() > deadline:
            raise TimeoutError(description)
        time.sleep(0.1)


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def run(args):
    manifest = read_manifest(args.manifest)
    args.output.mkdir(parents=True, exist_ok=True)
    report = dict(result='FAIL', manifest=manifest, checks=[], artifacts=[],
                  scenarioSha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  softwareCommit=subprocess.check_output(['git','rev-parse','HEAD'], cwd=ROOT, text=True).strip())
    root = None
    started = False
    try:
        sys.path.insert(0, str(ROOT/'software/scripts'))
        import _setupLibPaths  # noqa: F401
        import warm_tdm_api
        import warm_tdm_api.operations as ops
        from warm_tdm_api.operations.streamreader import StreamReader
        cli = warm_tdm_api.WarmTdmArgparse().parse_args(['--simManifest', str(args.manifest)])
        root = warm_tdm_api.GroupRoot(**warm_tdm_api.arg_dict(cli))
        require(manifest['config']['load']['profile'] in ('WAFER', 'WAFER_32', 'LOAD_BOARD'),
                'This scenario requires a 32-row, single-bank load')
        root.start()  # live identity check precedes the first DUT transaction
        started = True
        control = root.simulationSession
        report['liveDigest'] = control.liveDigest
        group = root.Group
        columns = list(group.HardwareGroup.ColumnBoard.values())
        rows = list(group.HardwareGroup.RowBoard.values())
        boards = columns+rows
        bicep = manifest['config']['boards'][0]['boardType'] == 'Bicep'
        ring = manifest['config']['transport'] == 'PgpRing'
        configs = [b.WarmTdmCore.WarmTdmCommon.WarmTdmConfig for b in boards]
        tx = columns[0].WarmTdmCore.Timing.TimingTx
        tx.EndRun()

        def passed(name, **data):
            report['checks'].append(dict(name=name, **data))
            print('PASS:', name, flush=True)

        def settle(ticks=10000):
            target = control.root.Control.Ticks.get()+ticks
            wait_for(lambda: control.root.Control.Ticks.get() >= target, 'Simulation did not advance', args.timeout)

        def observe(board, indices, expected, tolerance=4):
            def matches():
                actual = control.connector_values(board)
                return all(abs(int(actual[j])-value) <= tolerance for j,value in zip(indices,expected))
            wait_for(matches, f'Connector mismatch on board {board}: {indices}', args.timeout)
            return [int(control.connector_values(board)[j]) for j in indices]

        for i, board in enumerate(boards):
            rx = board.WarmTdmCore.Timing.TimingRx
            wait_for(lambda: rx.Locked.get(), f'Timing board {i} did not lock', args.timeout)
            if ring:
                require(configs[i].BoardId.get() == i, f'Ring address mismatch on board {i}')
        passed('timing and register transport', mode=manifest['config']['transport'])

        if bicep:
            for i, cfg in enumerate(configs):
                cfg.AnaPwrEn.set(False)
                wait_for(lambda: not cfg.DacReady.get(), 'Power-off readiness', args.timeout)
                require(control.status(i) & (1 << 12), 'DAC sleep did not assert')
                control.set_stimulus(i, rail_fault=1 << 6)
                cfg.AnaPwrEn.set(True)
                # This early request must be discarded by the startup FSM.
                cfg.DacOutputEnable.set(True, verify=False)
                settle(20000)
                require(not cfg.DacOutputEnable.get(), 'Early output-enable request was retained')
                require(cfg.DacStartupFault.get() & 1, 'Missing rail did not time out')
                require(not cfg.DacReady.get() and not cfg.DacOutputsEnabled.get(), 'Missing rail allowed outputs')
                control.set_stimulus(i)
                cfg.AnaPwrEn.set(False)
                wait_for(lambda: cfg.DacStartupState.get() == 0, 'Power-off state', args.timeout)
                cfg.AnaPwrEn.set(True)
                wait_for(lambda: cfg.DacReady.get(), 'DAC initialization did not finish', args.timeout)
                require(not cfg.DacOutputsEnabled.get(), 'Outputs enabled without explicit arm')
                cfg.DacOutputEnable.set(True)
                wait_for(lambda: cfg.DacOutputsEnabled.get(), 'Output arming failed', args.timeout)
            passed('missing rail, power cycle, initialization and explicit output arming')

            for i, board in enumerate(boards):
                common = board.WarmTdmCore.WarmTdmCommon
                control.set_stimulus(i, sensor_value=0x2340)
                settle(20000)
                temperatures = common.Tmp451.ReadTemperatures()
                require(abs(temperatures['local']-35.25) < 0.001, 'TMP451 temperature conversion')
                for monitor in (common.Pac1954_U26, common.Pac1954_U28):
                    require(monitor.ManufacturerId.get() == 0x54, 'PAC1954 identification')
                    monitor.ReadMeasurements()
                    for ch in range(4):
                        require(monitor.BusVoltageRaw[ch].get() == 0x2340+ch, 'PAC1954 snapshot/channel order')
                control.set_stimulus(i, sensor_nack=True)
                failed = False
                try:
                    common.Tmp451.ManufacturerId.get()
                except Exception:
                    failed = True
                require(failed, 'Injected NACK did not reach Rogue')
                control.set_stimulus(i)
                require(common.Tmp451.ManufacturerId.get() == 0x55, 'I2C did not recover')
            passed('telemetry snapshots, temperatures and I2C error recovery')

            for i, board in enumerate(columns):
                for block, offset in ((board.SAFb,0),(board.SQ1Fb,8),(board.SQ1Bias,16)):
                    codes = [8192+64*(ch+1) for ch in range(8)]
                    for ch, code in enumerate(codes):
                        block.OverrideRaw[ch].set(code)
                    expected = [(2*c-16383)*0.02/16384*24.9*5.02*1e6 for c in codes]
                    observe(i, list(range(offset,offset+8)), expected)
                # Drive both physical slow DACs; slow SQ1 is intentionally not
                # populated into the detector path, but all 16 DAC pins are observed.
                for ch in range(16):
                    board.Sq1BiasDac.Dac[ch].set(1024*(ch+1))
                observe(i, list(range(48,64)), [2.5*1024*(ch+1)/65536*1e6 for ch in range(16)])
                for ch in range(8):
                    board.SaBiasOffsetDac.Dac[ch].set(1024*(ch+1))
                    board.SaBiasOffsetDac.Dac[ch+8].set(0)
                    board.TesBias.Dac[ch].set(1024*(ch+1))
                observe(i, list(range(32,40)), [2*2.5*1024*(ch+1)/65536*1e6 for ch in range(8)])
                observe(i, list(range(24,32)), [2.5*1024*(ch+1)/65536/2480*1e9 for ch in range(8)])
                for ch in range(8):
                    board.TesBias.Delatch[ch].set(True)
                rg = 1/(1/1240+1/412)
                observe(i, list(range(24,32)), [2.5*1024*(ch+1)/65536/(2*rg)*1e9 for ch in range(8)])
                # Offset voltage must move only its corresponding ADC input.
                before = control.connector_values(i)
                for ch in range(8):
                    board.SaBiasOffsetDac.Dac[ch+8].set(64*(ch+1))
                expected = [int(before[40+ch])-2*(100/402)*3.65*2.5*64*(ch+1)/65536*1e6 for ch in range(8)]
                observe(i, list(range(40,48)), expected, tolerance=8)
            driver = rows[0].RowDacDriver
            driver.Mode.set(1)
            codes = [8192+16*(line+1) for line in range(32)]
            for line, code in enumerate(codes):
                driver.ManualSetRaw.set((code << 8)|line)
            expected = [(2*c-16383)*0.02/16384*24.9*5.02*49900/51049.7*1e6 for c in codes]
            observe(len(columns), list(range(32)), expected)
            passed('all row, fast-column, slow-DAC, TES, relay and offset connector mappings')

            if manifest['config']['load']['profile'] != 'LOAD_BOARD':
                # A small raw-code sweep checks the selected detector path and
                # channel isolation, independent of Python current conversions.
                board = columns[0]
                for ch in range(8):
                    board.SaBiasOffsetDac.Dac[ch].set(23600)  # about 60 uA SSA bias
                    board.SaBiasOffsetDac.Dac[ch+8].set(0)
                    board.SAFb.OverrideRaw[ch].set(8192)
                settle()
                baseline = control.connector_values(0)[40:48]
                response = []
                for code in range(8192, 9601, 128):
                    board.SAFb.OverrideRaw[0].set(code)
                    observe(0, [0], [(2*code-16383)*0.02/16384*24.9*5.02*1e6])
                    settle(500)
                    values = control.connector_values(0)[40:48]
                    require(all(abs(int(value)) < 10_000_000 for value in values),
                            'Invalid detector/ADC model output')
                    require(all(abs(int(values[ch])-int(baseline[ch])) <= 8 for ch in range(1,8)),
                            'SA feedback moved an unselected detector channel')
                    response.append(dict(code=code, adcMicrovolt=int(values[0])))
                span = max(p['adcMicrovolt'] for p in response)-min(p['adcMicrovolt'] for p in response)
                require(span > 1000, 'Selected detector response is flat')
                board.SAFb.OverrideRaw[0].set(8192)
                passed('selected detector response and channel isolation', samples=response)

            for i, cfg in enumerate(configs):
                control.set_stimulus(i, rail_fault=1 << 4)
                wait_for(lambda: not cfg.DacOutputsEnabled.get(), 'Rail loss did not inhibit', args.timeout)
                require(control.status(i) & (1 << 12), 'Rail loss did not assert physical sleep')
                indices = list(range(24 if i < len(columns) else 32))
                observe(i, indices, [0]*len(indices))
                control.set_stimulus(i)
                wait_for(lambda: cfg.DacReady.get(), 'Rail recovery did not initialize', args.timeout)
                require(not cfg.DacOutputsEnabled.get(), 'Rail recovery automatically rearmed outputs')
                cfg.DacOutputEnable.set(True)
            passed('rail-loss inhibition, model outputs and deliberate recovery')

            # Restore the timing receiver explicitly; automatic recovery is not assumed.
            control.set_stimulus(0, timing_disable=True)
            settle(20000)
            require(control.status(0) & (1 << 12), 'Clock interruption did not assert sleep')
            control.set_stimulus(0)
            for i, board in enumerate(boards):
                board.WarmTdmCore.Timing.TimingRx.ResetPll()
                wait_for(lambda: board.WarmTdmCore.Timing.TimingRx.Locked.get(), 'Timing relock failed', args.timeout)
                configs[i].AnaPwrEn.set(False)
                wait_for(lambda: configs[i].DacStartupState.get() == 0, 'Power-off state', args.timeout)
                configs[i].AnaPwrEn.set(True)
                wait_for(lambda: configs[i].DacReady.get(), 'Readiness after timing relock', args.timeout)
                configs[i].DacOutputEnable.set(True)
            passed('timing interruption and explicit relock')

            if ring:
                control.set_stimulus(1, pgp_disable=True)
                settle(20000)
                control.set_stimulus(1)
                for i, cfg in enumerate(configs):
                    def recovered():
                        try:
                            return cfg.BoardId.get() == i
                        except Exception:
                            return False
                    wait_for(recovered, 'PGP ring did not recover', args.timeout)
                passed('PGP interruption and register recovery')

        # Acquisition goes through the production ADC model, formatter and
        # normal host transport. Existing PID suites add closed-loop scenarios.
        for board in columns:
            board.InitDacAdc()
            require(board.Ad9681Alignment.Outcome.get() == 2, 'ADC alignment did not pass')
            board.ZeroFastDacs()
            # Readout samples are produced by the enabled DSP pipeline. Zero
            # gains exercise that pipeline without applying feedback corrections.
            for dsp in board.DataPath.AdcDsp.values():
                for name in ('P_Coef', 'I_Coef', 'D_Coef'):
                    if hasattr(dsp, name):
                        getattr(dsp, name).set(0.0)
        for board in rows:
            board.ZeroFastDacs()
        passed('ADC alignment')
        session = ops.Session(group)
        group.RowMap1x32()
        group.RowReadoutOrder.set([0,1])
        group.ColEnableMask.set((1 << (len(columns)*8))-1)
        session.setup_mux(num_pts=512, sample_num=64, sample_end_offset=32, enable_pid=True)
        tx.RowSequencesPerDaqReadout.set(1)

        def capture(name):
            writer = root.DataWriter
            require(not writer.IsOpen.get(), 'Data writer is already open')
            filename = str(args.output.resolve()/name)
            writer.DataFile.set(filename)
            report['artifacts'].append(filename)
            try:
                writer.Open()
                tx.StartRun()
                time.sleep(args.acquire_seconds)
            finally:
                try:
                    tx.EndRun()
                    # Keep the writer open while the final Ethernet batch
                    # flushes after its 80-us idle timeout. Wall-time capture
                    # windows may be shorter than a full batch in simulation.
                    settle(20000)
                finally:
                    writer.Close()
            return filename

        filename = capture('readout.dat')
        import numpy as np
        reader = StreamReader()
        reader.readStream(filename)
        expected_boards = len(columns) if ring else 1
        require(set(reader.data) == set(range(8*expected_boards)), 'Missing or misrouted column data')
        for col, data in reader.data.items():
            require(set(data) == {0,1}, f'Missing rows for column {col}')
            require(all(np.asarray(data[row]).size and np.all(np.isfinite(data[row])) for row in (0,1)),
                    f'Empty or non-finite data for column {col}')
        passed('ADC alignment and finite readout', columns=sorted(reader.data), rows=[0,1])
        dsp = columns[0].DataPath.AdcDsp[0]
        row_depth = 1 << manifest['config']['firmware']['rowAddrBits']
        full_mask = (1 << row_depth)-1
        dsp.RowEnableMask.set(full_mask ^ 1)
        try:
            masked_file = capture('masked-readout.dat')
            masked = StreamReader()
            masked.readStream(masked_file)
            expected = {(col, row) for col in range(8*expected_boards) for row in (0,1)}-{(0,0)}
            actual = {(col, row) for col, data in masked.data.items() for row, values in data.items()
                      if np.asarray(values).size}
            require(actual == expected, 'Readout mask suppressed the wrong channel/row')
        finally:
            dsp.RowEnableMask.set(full_mask)
        passed('exact per-channel row mask')
        report['result'] = 'PASS'
    except Exception as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
        print(report['error'], file=sys.stderr)
    finally:
        if root is not None:
            if root.simulationSession is not None and root.simulationSession.root is not None:
                report['controls'] = root.simulationSession.evidence()
            try:
                if started:
                    root.Group.HardwareGroup.ColumnBoard[0].WarmTdmCore.Timing.TimingTx.EndRun()
            except Exception as exc:
                report['cleanupError'] = str(exc)
                report['result'] = 'FAIL'
            finally:
                try:
                    root.stop()
                except Exception as exc:
                    report['stopError'] = str(exc)
                    report['result'] = 'FAIL'
        (args.output/'system-result.json').write_text(json.dumps(report, indent=2)+'\n')
    return 0 if report['result'] == 'PASS' else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--timeout', type=float, default=600)
    parser.add_argument('--acquire-seconds', type=float, default=30)
    return run(parser.parse_args())


if __name__ == '__main__':
    raise SystemExit(main())
