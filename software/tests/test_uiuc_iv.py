# This file is part of the WarmTDM software package. It is subject to
# the license terms in LICENSE.txt in the top-level directory and at:
# https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part may be copied, modified, propagated or distributed except under
# those license terms.
"""IV migration regressions: fake transport, real formats/reader/control flow."""
import importlib.util
import json
import logging
import math
import sys
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


iv = load('uiuc_iv', 'software/python/warm_tdm_api/operations/session/_iv.py')
align = load('uiuc_alignment', 'software/python/warm_tdm_api/operations/iv.py')
formats = load('uiuc_formats', 'firmware/python/warm_tdm/_DataFormats.py')


class Var:
    def __init__(self, value):
        self.current = value
        self.get = Mock(side_effect=lambda: self.current)
        self.set = Mock(side_effect=self._set)
        self.value = self.get
        self.addToGroup = Mock()

    def _set(self, value):
        self.current = value


def frame(index, pairs=((0, 0), (0, 0), (1, 0))):
    # Actual readout layout: three header words, sample words, trailing word.
    raw = bytearray(np.asarray([index, index + 100, index + 200], dtype='<u8').tobytes())
    for i, (col, row) in enumerate(pairs):
        raw += np.float32(i + 1).tobytes() + bytes([row, col, 0, 0])
    raw += bytes(8)
    return np.frombuffer(raw, dtype=np.uint8)


def bias(index, value=10, **kw):
    return dict(board_index=0, readout_count=index, row_seq_count=index+100,
                run_time=index+200, tes_bias=value, **kw)


class ReadoutTests(unittest.TestCase):
    def setUp(self):
        self.readouts = []
        for i in range(3):
            decoded = formats.DataReadout.from_numpy(frame(i))
            self.readouts.append(((decoded.readoutCount, decoded.rowSeqCount, decoded.runTime), decoded.samples))

    def test_old_uiuc_median_repeated_per_sample_with_missing_data_left_nan(self):
        with self.assertWarnsRegex(RuntimeWarning, '1 readout frame'):
            values = align.align_iv_bias(self.readouts, [bias(2, 4), bias(0, 10)])
        np.testing.assert_allclose(values[0][0], [10, 10, np.nan, np.nan, 4, 4], equal_nan=True)
        np.testing.assert_allclose(values[1][0], [10, np.nan, 4], equal_nan=True)

    def test_per_column_values_and_unselected_readback_median(self):
        result = align.align_iv_bias(self.readouts[:1], [bias(0, 6, version=1, bias_by_column={'0': 3})])
        self.assertEqual(result[0][0], [3, 3])
        self.assertEqual(result[1][0], [6])

    def test_identity_and_format_errors_are_explicit(self):
        for records in ([bias(0), bias(0)], [dict(bias(0), board_index=1)],
                        [bias(0, version=99)], [bias(0, float('nan'))],
                        [bias(0, samples=[dict(sample_index=0, row=3, col=0)])]):
            with self.subTest(records=records), self.assertRaises(ValueError):
                align.align_iv_bias(self.readouts[:1], records)

    def test_real_reader_keeps_readout_pid_config_and_iv(self):
        records = [(NS(channel=9), frame(0)),
                   (NS(channel=10), json.dumps(bias(0)).encode()),
                   (NS(channel=255), b'tree config'),
                   (NS(channel=0), np.zeros(formats.PID_DEBUG_FRAME_BYTES, dtype=np.uint8))]
        class Reader:
            def __init__(self, **kwargs): pass
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def records(self): return iter(records)
        fileio = NS(FileReader=Reader)
        rogue = NS(utilities=NS(fileio=fileio))
        pyrogue = NS(utilities=NS(fileio=fileio), yamlToData=lambda **kw: {'parsed': True})
        with patch.dict(sys.modules, {
            'uiuc_reader.iv': align, 'pyrogue': pyrogue, 'rogue': rogue,
            'rogue.utilities': rogue.utilities, 'rogue.utilities.fileio': fileio,
            'warm_tdm': formats, 'warm_tdm_api': NS(),
        }):
            module = load('uiuc_reader.streamreader', 'software/python/warm_tdm_api/operations/streamreader.py')
            reader = module.StreamReader()
            reader.readStream('fake.dat')
            self.assertEqual(reader.data[0][0], [1, 2])
            self.assertEqual(reader.iv_bias[0][0], [10, 10])
            self.assertTrue(reader.pid[0][0])
            self.assertEqual(reader.config, {'parsed': True})
            records[:] = [(NS(channel=9), frame(1))]
            reader.readStream('ordinary.dat')
            self.assertEqual(reader.data[0][0], [1, 2])
            self.assertEqual(reader.iv_bias, {})
            self.assertEqual(reader.iv_bias_current_frames, [])

    def make_recorder(self):
        emitted = []
        class Frame:
            def __init__(self, raw, error=False): self.raw, self.error = raw, error
            def lock(self): return nullcontext()
            def getError(self): return self.error
            def getPayload(self): return len(self.raw)
            def getNumpy(self, *args): return self.raw
        class Master:
            def _reqFrame(self, size, zero):
                return NS(write=lambda data, offset: emitted.append(json.loads(data)))
            def _sendFrame(self, out): pass
        class Device:
            def __init__(self, **kwargs):
                self._log = logging.getLogger('recorder_test')
                self.RxEnable = Var(False)
                self.ErrorCount = Var(0)
            def countReset(self): self.ErrorCount.set(0)
            def _acceptFrame(self, frame):
                if not self.RxEnable.get(): return
                if frame.getError(): self.ErrorCount.set(self.ErrorCount.get() + 1)
                else: self.process(frame)
            def add(self, node): setattr(self, node.name, getattr(node, 'function', node))
        def variable(name, value, **kwargs):
            node = Var(value)
            node.name = name
            return node
        stream = NS(Slave=object, Master=Master)
        rogue = NS(interfaces=NS(stream=stream))
        with patch.dict(sys.modules, {'rogue': rogue, 'rogue.interfaces': rogue.interfaces,
                'rogue.interfaces.stream': stream, 'warm_tdm': formats,
                'pyrogue': NS(DataReceiver=Device, LocalVariable=variable, LocalCommand=lambda **kw: NS(**kw))}):
            module = load('uiuc_sampler._TesBiasRecorder', 'firmware/python/warm_tdm/_TesBiasRecorder.py')
        board = NS(TesBias=NS(BiasCurrent={0: Var(2), 1: Var(8)}))
        recorder = module.TesBiasRecorder(board=board, board_index=0)
        recorder.Columns.set([0, 1])
        return recorder, emitted, Frame

    def test_recorder_snapshots_selection_and_emits_explicit_reference(self):
        recorder, emitted, Frame = self.make_recorder()
        recorder._acceptFrame(Frame(frame(0)))
        self.assertFalse(emitted)
        recorder.Start()
        recorder.Columns.set([7])  # Next Start only; current selection is frozen.
        recorder._acceptFrame(Frame(frame(0)))
        record, = emitted
        self.assertEqual(record['source'], 'host_cache_at_receive')
        self.assertEqual(record['reference_bias'], 5)
        self.assertNotIn('tes_bias', record)
        self.assertEqual(record['bias_by_column'], {'0': 2, '1': 8})
        self.assertEqual(recorder.RecordCount.get(), 1)
        values, refs = align.align_iv_bias(self.readouts[:1], emitted, include_reference=True)
        self.assertEqual(values[0][0], [2, 2])
        self.assertEqual(values[1][0], [8])
        self.assertEqual(refs[0][0], [5, 5])
        recorder.Stop()
        recorder._acceptFrame(Frame(frame(1)))
        self.assertEqual(len(emitted), 1)

    def test_recorder_latches_errors_without_raising_into_readout_stream(self):
        recorder, emitted, Frame = self.make_recorder()
        for invalid in ([], [True], [8], [0, 0]):
            recorder.Columns.set(invalid)
            with self.assertRaises(ValueError): recorder.Start()
            self.assertFalse(recorder.Recording.get())
        recorder.Columns.set([0])
        recorder.Start()
        with self.assertRaises(RuntimeError): recorder.Start()
        with self.assertLogs(recorder._log, 'ERROR'):
            recorder._acceptFrame(Frame(frame(0), error=True))
        self.assertEqual(recorder.ErrorCount.get(), 1)
        self.assertIn('transport', recorder.LastError.get())
        self.assertFalse(recorder.Recording.get())
        recorder.Start()
        self.assertEqual(recorder.ErrorCount.get(), 0)
        recorder.metadata()._sendFrame = Mock(side_effect=OSError('output failed'))
        with self.assertLogs(recorder._log, 'ERROR'):
            recorder._acceptFrame(Frame(frame(0)))
        self.assertEqual(recorder.RecordCount.get(), 0)
        self.assertIn('output failed', recorder.LastError.get())

    def test_new_metadata_keeps_reference_separate_from_unobserved_channel(self):
        record = dict(bias(0), version=2, reference_bias=3,
                      reference_columns=[0], bias_by_column={'0': 3})
        del record['tes_bias']
        values, refs = align.align_iv_bias(self.readouts[:1], [record], include_reference=True)
        self.assertEqual(values[0][0], [3, 3])
        self.assertTrue(math.isnan(values[1][0][0]))
        self.assertEqual(refs[1][0], [3])
        record['reference_columns'] = [1]
        with self.assertRaisesRegex(ValueError, 'reference'):
            align.align_iv_bias(self.readouts[:1], [record])


class AcquisitionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.now = 0.0
        self.on_sleep = lambda seconds: None
        def sleep(seconds):
            self.now += seconds
            self.on_sleep(seconds)
        patch.object(iv.time, 'sleep', side_effect=sleep).start()
        patch.object(iv.time, 'monotonic', side_effect=lambda: self.now).start()
        self.addCleanup(patch.stopall)
        self.nodes = {i: Var(20+i) for i in range(8)}
        self.tx = NS(Running=Var(False), StartRun=Mock(), EndRun=Mock())
        self.cb = NS(TesBias=NS(BiasCurrent=self.nodes),
                     WarmTdmCore=NS(Timing=NS(TimingTx=self.tx)))
        self.writer = NS(IsOpen=Var(False), AutoName=Mock(), DataFile=Var('test.dat'),
                         Open=Mock(), Close=Mock())
        self.proc = NS(Running=Var(False), Start=Mock(), Stop=Mock(), Message=Var(''),
                       UpdateRate=Var(10), CompletedRamps=Var(0), BypassColEnableMask=Var(False),
                       TesBiasWaveformGenerator={i: NS(Mode=Var(2), Frequency=Var(2),
                           TESBiasLow=Var(3), TESBiasHigh=Var(4), RampUp=Var(False)) for i in range(8)})
        self.proc.Start.side_effect = lambda: self.proc.Running.set(True)
        self.proc.Stop.side_effect = lambda: self.proc.Running.set(False)
        self.session = iv.IvMixin()
        self.session.cbs = {0: self.cb}
        self.session.coordinator_cb = self.cb
        self.session.chans_per_board = 8
        self.session.root = NS(DataWriter=self.writer)
        self.session.group = NS(TesBiasWaveformProcess=self.proc)
        self.recorder = NS(Recording=Var(False), RxEnable=Var(True), Columns=Var([7]), RecordCount=Var(1),
                           ErrorCount=Var(0), LastError=Var(''), Start=Mock(), Stop=Mock())
        self.recorder.Start.side_effect = lambda: self.recorder.Recording.set(True)
        self.recorder.Stop.side_effect = lambda: self.recorder.Recording.set(False)
        self.session.hwg = NS(TesBiasRecorder={0: self.recorder})
        self.session._require_output = lambda: self.tmp.name
        self.options = dict(kick_t=0, kick_wait=0, start_delay_sec=0)

    def test_stepped_success_keeps_endpoint_and_only_writes_selected_columns(self):
        path = self.session.take_IV_curve(iter([1, 3]), start=2, stop=0, step=1,
                    square_wave_on=False, **self.options)
        self.assertTrue(Path(path).parent.samefile(self.tmp.name))
        self.assertEqual([c.args[0] for c in self.nodes[1].set.call_args_list], [2, 500, 2, 2, 1, 0])
        self.assertEqual(self.nodes[3].get(), 0)
        self.nodes[0].set.assert_not_called()
        self.writer.Close.assert_called_once()
        self.tx.EndRun.assert_called_once()
        self.assertFalse(self.recorder.Recording.get())
        self.assertEqual(self.recorder.Columns.get(), [7])

    def test_interrupt_during_kick_restores_bias_and_owned_timing(self):
        def interrupt(seconds):
            if seconds == 0.3: raise KeyboardInterrupt()
        self.on_sleep = interrupt
        with self.assertRaises(KeyboardInterrupt):
            self.session.take_IV_curve([0, 1], kick_t=0.3, kick_wait=0, start_delay_sec=0)
        self.assertEqual(self.nodes[0].get(), 20)
        self.assertEqual(self.nodes[1].get(), 21)
        self.tx.EndRun.assert_called_once()
        self.writer.Open.assert_not_called()

    def test_partial_open_error_cleans_everything_preserves_existing_run(self):
        self.tx.Running.set(True)
        self.writer.Open.side_effect = OSError('partial open')
        with self.assertRaisesRegex(OSError, 'partial open'):
            self.session.take_IV_curve([0], **self.options)
        self.writer.Close.assert_called_once()
        self.tx.EndRun.assert_not_called()
        self.assertEqual(self.nodes[0].get(), 20)
        self.assertFalse(self.recorder.Recording.get())

    def test_restore_failure_does_not_skip_other_channels_or_timing(self):
        def write(value):
            if value == 20: raise OSError('restore failed')
            self.nodes[0].current = value
        self.nodes[0].set.side_effect = write
        self.writer.Open.side_effect = OSError('open failed')
        self.writer.Close.side_effect = OSError('close failed')
        with self.assertLogs(iv.log, 'ERROR'), self.assertRaisesRegex(OSError, 'open failed'):
            self.session.take_IV_curve([0, 1], **self.options)
        self.assertEqual(self.nodes[1].get(), 21)
        self.tx.EndRun.assert_called_once()

    def test_invalid_requests_never_write_or_start(self):
        for cols, extra in [([], {}), ([8], {}), ([1, 1], {}), ([True], {}),
                            ([0], {'step': -1}), ([0], {'kick': math.nan})]:
            with self.subTest(cols=cols, extra=extra), self.assertRaises(ValueError):
                self.session.take_IV_curve(cols, **self.options, **extra)
        self.tx.StartRun.assert_not_called()
        self.writer.Open.assert_not_called()
        self.nodes[0].set.assert_not_called()

    def test_rejects_existing_activity_and_multiple_boards(self):
        for var in (self.writer.IsOpen, self.proc.Running, self.recorder.Recording):
            var.set(True)
            with self.assertRaises(RuntimeError):
                self.session.take_IV_curve([0], **self.options)
            var.set(False)
        self.session.cbs[1] = self.cb
        with self.assertRaises(NotImplementedError):
            self.session.take_IV_curve([0], **self.options)
        self.tx.StartRun.assert_not_called()

    def test_ramp_waits_for_endpoint_ack_and_restores_generator_settings(self):
        def progress(seconds):
            if self.proc.Running.get() and self.now >= 1.5:
                self.proc.CompletedRamps.set(1)
        self.on_sleep = progress
        self.session.take_IV_curve_2([2], ramp_duration_sec=1, **self.options)
        self.assertGreaterEqual(self.now, 1.5)
        self.assertEqual(self.nodes[2].get(), 0)
        self.proc.Stop.assert_called_once()
        self.assertEqual(self.proc.TesBiasWaveformGenerator[2].Mode.get(), 2)
        self.assertFalse(self.proc.BypassColEnableMask.get())
        self.writer.Close.assert_called_once()

    def test_recording_failure_during_dwell_restores_biases_and_closes_file(self):
        def fail(seconds):
            if self.recorder.Recording.get():
                self.recorder.ErrorCount.set(1)
                self.recorder.LastError.set('injected stream error')
                self.recorder.Recording.set(False)
        self.on_sleep = fail
        with self.assertRaisesRegex(RuntimeError, 'injected stream error'):
            self.session.take_IV_curve([0], step_t=10, square_wave_on=False, **self.options)
        self.assertLess(self.now, 1)
        self.assertEqual(self.nodes[0].get(), 20)
        self.writer.Close.assert_called_once()
        self.tx.EndRun.assert_called_once()

    def test_recording_failure_on_stop_and_missing_records_are_not_success(self):
        for failure_at_stop in (False, True):
            self.recorder.RecordCount.set(0 if not failure_at_stop else 1)
            def stop():
                self.recorder.Recording.set(False)
                if failure_at_stop:
                    self.recorder.ErrorCount.set(1)
                    self.recorder.LastError.set('last callback failed')
            self.recorder.Stop.side_effect = stop
            with self.subTest(failure_at_stop=failure_at_stop), self.assertRaises(RuntimeError):
                self.session.take_IV_curve([0], square_wave_on=False, **self.options)
            self.assertEqual(self.nodes[0].get(), 20)
            self.assertFalse(self.recorder.Recording.get())

    def test_missing_endpoint_ack_times_out_and_restores(self):
        with self.assertRaisesRegex(TimeoutError, 'endpoint'):
            self.session.take_IV_curve_2([2], ramp_duration_sec=0.1, **self.options)
        self.proc.Stop.assert_called_once()
        self.assertEqual(self.nodes[2].get(), 22)
        self.tx.EndRun.assert_called_once()
        self.writer.Close.assert_called_once()



class RawCaptureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.module = load('uiuc_raw', 'software/python/warm_tdm_api/operations/session/_acquisition.py')
        self.receiver = NS(SaveData=Var(False), LastSavedFileName=Var('old.npy'),
                           SavedFilePath=Var(''), MillisecondTimestamp=Var(False),
                           PlotColumn=Var(0), PlotWaveform=Var(False))
        self.capture = NS(AllChannels=Var(True), SelectedChannel=Var(0), Decimation=Var(0),
                          CaptureWaveform=Mock())
        self.session = self.module.AcquisitionMixin()
        self.session.hwg = NS(WaveformCaptureReceiver=self.receiver)
        self.session.col_to_board_chan = lambda col: (0, col)
        self.session.cbs = {0: NS(DataPath=NS(WaveformCapture=self.capture))}
        self.session._require_output = lambda: self.tmp.name
        self.now = 0.0
        def sleep(seconds): self.now += seconds
        patch.object(self.module, 'time', NS(monotonic=lambda: self.now, sleep=sleep)).start()
        self.addCleanup(patch.stopall)

    def test_success_uses_millisecond_names_and_restores_settings(self):
        target = Path(self.tmp.name) / 'raw.npy'
        def captured():
            self.assertTrue(self.receiver.MillisecondTimestamp.get())
            target.write_bytes(b'waveform')
            self.receiver.LastSavedFileName.set(str(target))
        self.capture.CaptureWaveform.side_effect = captured
        self.assertEqual(self.session.take_raw(2), str(target))
        self.assertFalse(self.receiver.SaveData.get())
        self.assertFalse(self.receiver.MillisecondTimestamp.get())

    def test_trigger_failure_and_timeout_restore_settings(self):
        self.capture.CaptureWaveform.side_effect = OSError('trigger')
        with self.assertRaisesRegex(OSError, 'trigger'):
            self.session.take_raw(0)
        self.assertFalse(self.receiver.SaveData.get())
        self.capture.CaptureWaveform.side_effect = None
        with self.assertRaises(TimeoutError):
            self.session.take_raw(0, timeout_sec=0.2)
        self.assertAlmostEqual(self.now, 0.2)
        self.assertFalse(self.receiver.SaveData.get())
        self.assertFalse(self.receiver.MillisecondTimestamp.get())


class PlotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Load plotting dependencies outside patch.dict: reverting sys.modules
        # after lazy imports otherwise creates duplicate Matplotlib classes.
        try:
            import matplotlib.pyplot as plt
            import scipy.signal
        except ImportError as exc:
            raise unittest.SkipTest('Plot checks require matplotlib and scipy') from exc
        plt.close(plt.figure())
        channels = load('uiuc_channels', 'software/python/warm_tdm_api/operations/channels.py')
        with patch.dict(sys.modules, {'uiuc_plot.channels': channels}):
            units = load('uiuc_plot.unit_conversions', 'software/python/warm_tdm_api/operations/unit_conversions.py')
        cls.data_class = type('StreamData', (), {})
        with patch.dict(sys.modules, {'uiuc_plot.data': NS(StreamData=cls.data_class, PidDebugData=type('Pid', (), {})),
                'uiuc_plot.channels': channels, 'uiuc_plot.unit_conversions': units}):
            cls.module = load('uiuc_plot.analysis', 'software/python/warm_tdm_api/operations/analysis.py')

    def tearDown(self):
        self.module.plt.close('all')

    def sample_data(self):
        sd = self.data_class()
        sd.data = {0: {0: [0, 1, 12, 13, 14, 15, 16, 17]}}
        sd.iv_bias = {0: {0: [10, 10, float('nan'), 8, 7, 6, 5, 4]}}
        sd.iv_reference_bias = {0: {0: [5] * 8}}
        sd.file_name = 'synthetic.dat'
        sd.config = {}
        return sd

    def test_step_stitch_preserves_input_and_small_changes(self):
        values = np.array([0, 1, 12, 13])
        fixed = self.module.func_step_stitch(values, step=5)
        np.testing.assert_array_equal(values, [0, 1, 12, 13])
        np.testing.assert_array_equal(fixed, [0, 1, 1, 2])
        self.assertEqual(len(self.module.func_step_stitch([])), 0)

    def test_iv_plot_uses_per_sample_bias_and_correct_na_scale(self):
        sd = self.sample_data()
        result, same = self.module.plot_IV_data('c0r0', stream_data_id=sd, sq1fb_to_pA=1000)
        self.assertIs(same, sd)
        data = result['c0r0']
        self.assertEqual(len(data['bias']), len(data['y']))
        self.assertTrue(math.isnan(data['bias'][2]))
        line = self.module.plt.gcf().axes[0].lines[0]
        np.testing.assert_allclose(line.get_ydata(), data['y_ms'] / 1000)
        np.testing.assert_array_equal(data['y'], np.array(sd.data[0][0]) * 1000)

    def test_iv_reference_plot_requires_explicit_selection(self):
        sd = self.sample_data()
        sd.iv_bias[0][0] = [math.nan] * 8
        with self.assertRaisesRegex(ValueError, 'No channel bias'):
            self.module.plot_IV_data('c0r0', stream_data_id=sd, sq1fb_to_pA=1000)
        result, _ = self.module.plot_IV_data('c0r0', stream_data_id=sd,
                                           sq1fb_to_pA=1000, bias_source='reference')
        np.testing.assert_array_equal(result['c0r0']['bias'], [5] * 8)
        self.assertEqual(result['c0r0']['bias_source'], 'reference')

    def test_stitching_changes_display_but_not_asd_or_original_samples(self):
        sd = self.sample_data()
        result = self.module.plot_stream_data('c0r0', stream_data_id=sd, fs=10,
                    sq1fb_to_pA=1000, step_stitch=True, fix_step_size=5000, nperseg=2)['c0r0']
        self.assertFalse(np.allclose(result['y_display'], result['y_ms']))
        freq, psd, asd = self.module.compute_asd(result['y_ms'], 10, nperseg=2)
        np.testing.assert_array_equal(result['asd'], asd)
        self.assertEqual(sd.data[0][0][2], 12)

    def test_compact_grid_keeps_all_rows_and_names(self):
        curve = dict(biasValues=[1], bestIndex=0, peaks=[1], phinots=[2], xValues=[0, 1],
                     curves=[[0, 1]], highPoints=[(1, 1)], lowPoints=[(0, 0)], xOut=0.5, yOut=0.5)
        with patch.object(self.module.plt, 'show'):
            self.module.plot_sq1curves([[curve] for _ in range(10)], [0], range(10),
                                       row_names=[f'physical {i}' for i in range(10)], compact_plot=True)
        axes = [ax for ax in self.module.plt.gcf().axes if ax.get_visible()]
        self.assertEqual(len(axes), 10)
        self.assertIn('physical 9', axes[-1].get_title())


if __name__ == '__main__':
    unittest.main()
