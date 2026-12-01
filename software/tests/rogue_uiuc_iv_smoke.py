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
from types import ModuleType, SimpleNamespace
import unittest

import numpy as np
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
sampler_module = load('iv_smoke._IvReadback', 'firmware/python/warm_tdm/_IvReadback.py')
reader_module = load('iv_smoke.streamreader', 'software/python/warm_tdm_api/operations/streamreader.py')


class RuntimeTests(unittest.TestCase):
    def test_stream_writer_reader_and_sampler(self):
        writer = rogue.utilities.fileio.StreamWriter()
        source = rogue.interfaces.stream.Master()
        enable = SimpleNamespace(value=lambda: self.enabled)
        board = SimpleNamespace(TesBias=SimpleNamespace(BiasCurrent={
            0: SimpleNamespace(value=lambda: 2.5),
            1: SimpleNamespace(value=lambda: 8.5)}))
        sampler = sampler_module.IVReadbackSampler(
            data_writer=writer, board=board, board_index=0,
            enable=enable, columns=SimpleNamespace(value=lambda: [0, 1]))
        source >> writer.getChannel(9)
        source >> sampler

        def send(index):
            raw = bytearray(np.asarray([index, index + 100, index + 200], dtype='<u8').tobytes())
            for col in (0, 0, 1):
                raw += np.float32(col + 1).tobytes() + bytes([0, col, 0, 0])
            raw += bytes(8)
            frame = source._reqFrame(len(raw), True)
            frame.write(raw, 0)
            source._sendFrame(frame)

        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / 'iv.dat')
            writer.open(path)
            try:
                self.enabled = False
                send(0)
                self.enabled = True
                send(1)
            finally:
                writer.close()
            reader = reader_module.StreamReader()
            with self.assertWarnsRegex(RuntimeWarning, '1 readout frame'):
                reader.readStream(path)
            self.assertEqual(reader.data[0][0], [1, 1, 1, 1])
            np.testing.assert_allclose(reader.iv_bias[0][0], [np.nan, np.nan, 2.5, 2.5])
            np.testing.assert_allclose(reader.iv_bias[1][0], [np.nan, 8.5])
            record, = reader.iv_bias_current_frames
            self.assertEqual(record['source'], 'host_cache_at_receive')
            self.assertEqual(record['tes_bias'], 5.5)
            self.assertEqual(record['version'], 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
