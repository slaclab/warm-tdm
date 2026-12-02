# This file is part of the WarmTDM software package. It is subject to
# the license terms in LICENSE.txt in the top-level directory and at:
# https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part may be copied, modified, propagated or distributed except under
# those license terms.
"""Real Rogue stream/file round trip with synthetic readout; no board access.

Run explicitly in a Rogue environment:
    python software/tests/rogue_uiuc_iv_smoke.py
"""

import importlib.util
from pathlib import Path
import sys
import tempfile
import threading
from types import ModuleType, SimpleNamespace
import unittest

import numpy as np
import pyrogue as pr
import pyrogue.interfaces
import pyrogue.utilities.fileio
import rogue.interfaces.stream
import rogue.utilities.fileio

ROOT = Path(__file__).resolve().parents[2]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# Load the production stream components without constructing a hardware Group.
formats = load('warm_tdm', 'firmware/python/warm_tdm/_DataFormats.py')
sys.modules['warm_tdm_api'] = ModuleType('warm_tdm_api')
load('iv_smoke.iv', 'software/python/warm_tdm_api/operations/iv.py')
recorder_module = load('iv_smoke._TesBiasRecorder', 'firmware/python/warm_tdm/_TesBiasRecorder.py')
reader_module = load('iv_smoke.streamreader', 'software/python/warm_tdm_api/operations/streamreader.py')


class RuntimeTests(unittest.TestCase):
    def test_stream_writer_reader_and_remote_recorder(self):
        writer = rogue.utilities.fileio.StreamWriter()
        source = rogue.interfaces.stream.Master()
        board = SimpleNamespace(TesBias=SimpleNamespace(BiasCurrent={
            0: SimpleNamespace(value=lambda: 2.5),
            1: SimpleNamespace(value=lambda: 8.5)}))
        recorder = recorder_module.TesBiasRecorder(name='Recorder', board=board, board_index=0)
        root = pr.Root(name='Smoke', pollEn=False)
        root.add(recorder)
        server = pyrogue.interfaces.ZmqServer(root=root, addr='127.0.0.1', port=0)
        root.addInterface(server)
        self.addCleanup(root.stop)
        root.start()
        client = pyrogue.interfaces.VirtualClient(addr='127.0.0.1', port=server.port())
        self.addCleanup(client.stop)
        remote = client.root.Recorder
        remote.Columns.set([0])
        source >> writer.getChannel(9)
        source >> recorder
        recorder.metadata() >> writer.getChannel(10)

        def send(index, error=False):
            raw = bytearray(np.asarray([index, index + 100, index + 200], dtype='<u8').tobytes())
            for col in (0, 0, 1):
                raw += np.float32(col + 1).tobytes() + bytes([0, col, 0, 0])
            raw += bytes(8)
            frame = source._reqFrame(len(raw), True)
            frame.write(raw, 0)
            if error:
                frame.setError(1)
            source._sendFrame(frame)

        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / 'iv.dat')
            writer.open(path)
            try:
                send(0)
                remote.Start()
                send(1)
                remote.Stop()
                self.assertFalse(remote.Recording.get())
                self.assertEqual(remote.RecordCount.get(), 1)
                self.assertEqual(remote.FrameCount.get(), 1)
                self.assertGreater(remote.ByteCount.get(), 0)
                self.assertEqual(remote.ErrorCount.get(), 0)
            finally:
                writer.close()
            reader = reader_module.StreamReader()
            with self.assertWarnsRegex(RuntimeWarning, '1 readout frame'):
                reader.readStream(path)
            self.assertEqual(reader.data[0][0], [1, 1, 1, 1])
            np.testing.assert_allclose(reader.iv_bias[0][0], [np.nan, np.nan, 2.5, 2.5])
            np.testing.assert_allclose(reader.iv_bias[1][0], [np.nan, np.nan])
            record, = reader.iv_bias_current_frames
            self.assertEqual(record['source'], 'host_cache_at_receive')
            self.assertEqual(record['reference_bias'], 2.5)
            self.assertEqual(record['version'], 2)
            np.testing.assert_allclose(reader.iv_reference_bias[1][0], [np.nan, 2.5])

        # Inherited transport errors must be visible to the remote acquisition
        # client and counted once, without escaping the source's send call.
        remote.Start()
        send(2, error=True)
        self.assertEqual(remote.ErrorCount.get(), 1)
        self.assertIn('transport error', remote.LastError.get())
        self.assertFalse(remote.Recording.get())
        self.assertEqual(remote.RecordCount.get(), 0)
        remote.Stop()

    def test_stop_waits_for_callback_and_exposes_failure(self):
        entered, release, stopped = threading.Event(), threading.Event(), threading.Event()
        def blocked_bias():
            entered.set()
            if not release.wait(3):
                raise TimeoutError('test did not release callback')
            raise ValueError('injected cache failure')
        board = SimpleNamespace(TesBias=SimpleNamespace(BiasCurrent={
            0: SimpleNamespace(value=blocked_bias)}))
        recorder = recorder_module.TesBiasRecorder(name='Recorder', board=board, board_index=0)
        root = pr.Root(name='Smoke', pollEn=False)
        root.add(recorder)
        self.addCleanup(root.stop)
        root.start()
        recorder.Columns.set([0])
        recorder.Start()
        source = rogue.interfaces.stream.Master()
        source >> recorder
        raw = bytearray(np.asarray([1, 2, 3], dtype='<u8').tobytes())
        raw += np.float32(1).tobytes() + bytes(12)
        frame = source._reqFrame(len(raw), True)
        frame.write(raw, 0)
        sending = threading.Thread(target=source._sendFrame, args=(frame,))
        def stop():
            recorder.Stop()
            stopped.set()
        stopping = threading.Thread(target=stop)
        try:
            sending.start()
            self.assertTrue(entered.wait(2))
            stopping.start()
            self.assertFalse(stopped.wait(0.05))
        finally:
            release.set()
            sending.join(3)
            if stopping.ident is not None:
                stopping.join(3)
        self.assertTrue(stopped.is_set())
        self.assertEqual(recorder.ErrorCount.get(), 1)
        self.assertIn('injected cache failure', recorder.LastError.get())
        self.assertFalse(recorder.Recording.get())
        self.assertEqual(recorder.RecordCount.get(), 0)
        recorder.Start()
        self.assertEqual(recorder.ErrorCount.get(), 0)
        self.assertEqual(recorder.LastError.get(), '')
        recorder.Stop()


if __name__ == '__main__':
    unittest.main(verbosity=2)
