# This file is part of the WarmTDM software package. It is subject to
# the license terms in LICENSE.txt in the top-level directory and at:
# https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part may be copied, modified, propagated or distributed except under
# those license terms.
"""Exercise existing command closures and PromLoader with fake hardware only."""
import argparse
import ast
from contextlib import nullcontext
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, Mock, patch

import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def closure(path, name, env):
    tree = ast.parse((ROOT / path).read_text())
    node = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == name)
    node.decorator_list = []
    module = ast.Module(body=[node], type_ignores=[])
    exec(compile(module, str(path), 'exec'), env)
    return env[name]


class IntegerFluxQuantumTests(unittest.TestCase):
    def functions(self, slope):
        dev = SimpleNamespace(
            amp=SimpleNamespace(currentPerLsb=Mock(return_value=slope)),
            FluxQuantumRaw=SimpleNamespace(set=Mock(), get=Mock()))
        path = 'firmware/python/warm_tdm/_AdcDsp.py'
        setter = closure(path, '_setFluxQuantum', {'self': dev,
                         '_setFluxQuantumRegisters': dev.FluxQuantumRaw.set})
        getter = closure(path, '_getFluxQuantum', {'self': dev})
        return dev, setter, getter

    def test_quantum_is_a_difference_for_either_amplifier_polarity(self):
        for slope in (0.125, -0.125):
            dev, setter, getter = self.functions(slope)
            for value, expected in ((0.0, 0), (0.125, 1), (250.0, 2000),
                                    (1023.875, 8191), (1.26, 10)):
                with self.subTest(slope=slope, value=value):
                    setter(value, write=False)
                    dev.FluxQuantumRaw.set.assert_called_with(expected, False)
                    dev.FluxQuantumRaw.get.return_value = expected
                    self.assertEqual(getter(read=True), expected * abs(slope))
                    dev.FluxQuantumRaw.get.assert_called_with(read=True)

    def test_invalid_periods_do_not_write_hardware(self):
        dev, setter, getter = self.functions(-0.125)
        for value in (-1.0, 0.01, 1024.0):
            with self.subTest(value=value), self.assertRaises(ValueError):
                setter(value, write=True)
        dev.FluxQuantumRaw.set.assert_not_called()
        dev.FluxQuantumRaw.get.return_value = 0x3fff  # raw signed -1
        with self.assertRaises(ValueError):
            getter(read=True)


class BatchHelpersTests(unittest.TestCase):
    def test_all_fast_dacs_stages_all_channels_before_flushing_each_driver(self):
        for variant in ['Rev1ColumnBoard', 'Rev1ColumnAwaXeBoard']:
            with self.subTest(variant=variant):
                events = []
                dev = SimpleNamespace(root=SimpleNamespace(updateGroup=lambda: nullcontext()))
                for name in ['SAFb', 'SQ1Fb', 'SQ1Bias']:
                    leaves = {i: SimpleNamespace(set=Mock(side_effect=lambda *, value, write, n=name, c=i:
                        events.append(('stage', n, c, value, write)))) for i in range(8)}
                    setattr(dev, name, SimpleNamespace(OverrideRaw=leaves,
                        writeAndVerifyBlocks=Mock(side_effect=lambda n=name: events.append(('flush', n)))))
                fn = closure(f'firmware/python/warm_tdm/_{variant}.py', 'AllFastDacs', {'self': dev})
                fn(1234)
                self.assertEqual(len(events), 27)
                self.assertTrue(all(e[0]=='stage' and e[3:]==(1234, False) for e in events[:24]))
                self.assertEqual(events[24:], [('flush', 'SAFb'), ('flush', 'SQ1Fb'), ('flush', 'SQ1Bias')])

    def test_fir_taps_respects_cache_only_and_batched_write(self):
        for write in [False, True]:
            with self.subTest(write=write):
                events = []
                taps = np.array([0.1, 0.8, 0.1])
                filters = {i: SimpleNamespace(Taps=SimpleNamespace(set=Mock(
                    side_effect=lambda value, write, c=i: events.append(('stage', c, value.copy(), write)))),
                    writeAndVerifyBlocks=Mock(side_effect=lambda c=i: events.append(('flush', c)))) for i in range(8)}
                dev = SimpleNamespace(root=SimpleNamespace(updateGroup=lambda: nullcontext()), FirFilter=filters)
                firwin = Mock(return_value=taps)
                fn = closure('firmware/python/warm_tdm/_DataPath.py', 'setFirTaps',
                    {'self': dev, 'numberTaps': 3, 'scipy': SimpleNamespace(signal=SimpleNamespace(firwin=firwin))})
                fn(1e6, write)
                firwin.assert_called_once_with(3, 1e6, fs=125e6, window='hamming')
                self.assertEqual(len(events), 16 if write else 8)
                for event in events[:8]:
                    self.assertEqual(event[0], 'stage')
                    np.testing.assert_array_equal(event[2], taps)
                    self.assertIs(event[3], False)
                self.assertEqual(events[8:], [('flush', i) for i in range(8)] if write else [])


class PromLoaderTests(unittest.TestCase):
    READ_FLAGS = 0x00700001
    WRITE_ENABLE = 0x80060000
    EXIT_4BYTE = 0x80E90000

    def setUp(self):
        self.events = []
        self.avs = [SimpleNamespace(path=f'Board[{i}].AxiVersion', readBlocks=Mock(), waitBlocks=Mock(),
            printStatus=Mock(), FpgaReload=Mock(side_effect=lambda c=i: self.events.append(('reload', c))))
            for i in range(2)]
        self.proms = [SimpleNamespace(path=f'Board[{i}].Prom', enable=SimpleNamespace(set=Mock()),
            parent=SimpleNamespace(AxiVersion=self.avs[i]),
            READ_MASK=0, WRITE_MASK=0x80000000, FLAG_STATUS_REG=0x700000,
            FLAG_STATUS_RDY=0x80, WRITE_ENABLE_CMD=0x060000, ADDR_EXIT_CMD=0xE90000,
            setCmdReg=Mock(side_effect=lambda cmd, c=i: self.events.append(('spi', c, cmd))),
            getCmdReg=Mock(return_value=0x80),
            LoadMcsFile=Mock(side_effect=lambda image, c=i: self.events.append(('load', c, image))))
            for i in range(2)]
        for av, prom in zip(self.avs, self.proms):
            av.parent = prom.parent
            av.parent.AxiMicronN25Q = prom
        self.root = MagicMock()
        self.root.__enter__.return_value = self.root
        self.root.Group.HardwareGroup.ColumnBoard = {0: SimpleNamespace(WarmTdmCore=
            SimpleNamespace(WarmTdmCommon=SimpleNamespace(AxiVersion=self.avs[0])))}
        self.root.find.side_effect = lambda name: self.avs if name=='AxiVersion' else self.proms
        self.factory = Mock(return_value=self.root)
        self.api = SimpleNamespace(WarmTdmArgparse=argparse.ArgumentParser, arg_dict=lambda a: {}, GroupRoot=self.factory)

    def invoke(self, args, responses):
        with patch.dict(sys.modules, {'warm_tdm_api': self.api, 'warm_tdm': SimpleNamespace(),
                                      'pyrogue': SimpleNamespace(addLibraryPath=Mock()), 'rogue': SimpleNamespace()}), \
             patch.object(sys, 'argv', ['PromLoader'] + args), \
             patch('builtins.input', side_effect=responses):
            try:
                runpy.run_path(str(ROOT/'software/scripts/PromLoader'))
            except SystemExit as exc:
                if exc.code not in (None, 0):
                    raise

    def test_program_reload_targets_only_selected_prom_sibling(self):
        self.proms[1].getCmdReg.side_effect = [0x81, 0x81, 0x80]
        self.invoke(['--path','/tmp/candidate.mcs','--reload'], ['1','y'])
        self.assertEqual(self.events, [
            ('load', 1, '/tmp/candidate.mcs'),
            ('spi', 1, self.READ_FLAGS), ('spi', 1, self.READ_FLAGS),
            ('spi', 1, self.WRITE_ENABLE), ('spi', 1, self.EXIT_4BYTE),
            ('spi', 1, self.READ_FLAGS), ('reload', 1)])

    def test_program_without_reload_leaves_programming_path_unchanged(self):
        self.invoke(['--path', '/tmp/candidate.mcs'], ['0', 'y'])
        self.assertEqual(self.events, [('load', 0, '/tmp/candidate.mcs')])

    def test_exit_must_be_verified_before_reload(self):
        self.proms[0].getCmdReg.return_value = 0x81
        with self.assertRaisesRegex(RuntimeError, '0x81'):
            self.invoke(['--path', '/tmp/candidate.mcs', '--reload'], ['0', 'y'])
        self.assertIn(('spi', 0, self.EXIT_4BYTE), self.events)
        self.avs[0].FpgaReload.assert_not_called()

    def test_reload_only_never_programs(self):
        # First SPI response after configuration can be invalid.
        self.proms[1].getCmdReg.side_effect = [0xff, 0x80]
        self.invoke(['--reload-only'], ['1','y'])
        self.proms[1].enable.set.assert_called_once_with(True)
        self.assertEqual(self.events, [
            ('spi', 1, self.READ_FLAGS), ('spi', 1, self.READ_FLAGS), ('reload', 1)])

    def test_reload_all_keeps_coordinator_connection_until_last(self):
        self.invoke(['--reload-only'], ['all','y'])
        self.assertEqual(self.events, [
            ('spi', 1, self.READ_FLAGS), ('spi', 1, self.READ_FLAGS),
            ('spi', 0, self.READ_FLAGS), ('spi', 0, self.READ_FLAGS),
            ('reload', 1), ('reload', 0)])

    def test_bad_flash_status_on_coordinator_prevents_all_reloads(self):
        for status in (0x00, 0x90, 0xff):
            with self.subTest(status=status), self.assertRaisesRegex(RuntimeError, 'reload aborted'):
                self.proms[0].getCmdReg.return_value = status
                self.invoke(['--reload-only'], ['all', 'y'])
        self.assertTrue(all(event[0] == 'spi' and event[2] == self.READ_FLAGS
                            for event in self.events))

    def test_local_package_flag_is_explicitly_supported(self):
        self.invoke(['--local', '--reload-only'], ['0', 'y'])
        self.assertEqual(self.events[-1], ('reload', 0))

    def test_program_failure_never_reloads(self):
        self.proms[0].LoadMcsFile.side_effect = OSError('flash failed')
        with self.assertRaises(OSError):
            self.invoke(['--path','/tmp/candidate.mcs','--reload'], ['0','y'])
        self.assertEqual(self.events, [])

    def test_negative_index_cannot_silently_select_last_board(self):
        with self.assertRaises(ValueError):
            self.invoke(['--reload-only'], ['-1','y'])
        self.assertEqual(self.events, [])

    def test_unknown_and_conflicting_flags_rejected_before_connection(self):
        for args in [['--reloadd'], ['--reload','--reload-only']]:
            with self.assertRaises(SystemExit):
                self.invoke(args, [])
        self.factory.assert_not_called()


if __name__ == '__main__':
    unittest.main()
