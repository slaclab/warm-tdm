# This file is part of Warm TDM. It is subject to the license terms in
# LICENSE.txt in the top-level directory and at:
# https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part may be copied, modified, propagated or distributed except under
# those license terms.
"""Real PyRogue transactions for firmware-selected power-sync profiles.

Run explicitly in a Rogue environment: python software/tests/rogue_power_sync_smoke.py
No hardware, network, GUI, or full board models are needed. A guarded memory
slave rejects partial mode words, so the test checks actual packed bus writes.
"""
import ast
from contextlib import contextmanager, ExitStack
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import pyrogue as pr
import rogue.interfaces.memory as rim

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('power_sync_timing', ROOT/'firmware/python/warm_tdm/_TimingTx.py')
module = importlib.util.module_from_spec(spec)
with patch.dict(sys.modules, {'warm_tdm': SimpleNamespace()}):
    spec.loader.exec_module(module)


def mode_word(mask):
    return sum(((mask >> bit) & 1) << (2*bit) for bit in range(3))


class ProfileMemory(rim.Slave):
    def __init__(self, mask, actual):
        super().__init__(4, 0x1000)
        self.actual = actual
        self.values = {0x80: 0x2A, 0x1C: 2,
                       0x88: (mask << 8) | 1}
        self.writes = []
        self.reads = []
        self.fail = None
        self.invalid = []

    def _doTransaction(self, transaction):
        with transaction.lock():
            address = transaction.address()
            if address == self.fail:
                transaction.error('Injected profile read failure')
                return
            if transaction.type() in (rim.Write, rim.Post):
                data = bytearray(transaction.size())
                transaction.getData(data, 0)
                value = int.from_bytes(data, 'little')
                if address == 0x80 and self.actual is not None:
                    valid = all(((value >> (2*bit)) & 3) in (2, (self.actual >> bit) & 1)
                                for bit in range(3))
                    if not valid:
                        self.invalid.append(value)
                        transaction.error('Unsafe intermediate mode word')
                        return
                self.values[address] = value
                self.writes.append((address, value))
            else:
                self.reads.append(address)
                transaction.setData(self.values.get(address, 0).to_bytes(transaction.size(), 'little'), 0)
            transaction.done()


@contextmanager
def timing(mask=6, bicep=True):
    memory = ProfileMemory(mask, mask if bicep else None)
    root = pr.Root(pollEn=False, initRead=False, initWrite=False, timeout=1)
    tx = module.TimingTx(name='TimingTx', boardType='Bicep' if bicep else 'Rev1',
                         memBase=memory)
    root.add(tx)
    root.start()
    try:
        assert not memory.writes and not memory.reads
        yield tx, memory
    finally:
        root.stop()


class PowerSyncProfiles(unittest.TestCase):
    def test_all_compiled_masks_commit_atomically(self):
        for mask in range(8):
            with self.subTest(mask=mask), timing(mask) as (tx, memory):
                self.assertEqual(tx.PwrSyncStaticLevels.get(), mask)
                tx.setPowerSync(False)
                self.assertEqual([value for addr, value in memory.writes if addr == 0x80], [mode_word(mask)])
                self.assertFalse(memory.invalid)
                self.assertEqual(memory.values[0x1C] & 2, 0)
                tx.setPowerSync(True)
                self.assertEqual(memory.values[0x80], 0x2A)
                self.assertEqual(memory.values[0x1C] & 2, 2)

    def test_rev1_reports_reset_mask_and_retains_all_low_operating_mode(self):
        with timing(4, bicep=False) as (tx, memory):
            self.assertEqual(tx.PwrSyncInit.get(), 4)
            self.assertEqual(tx.PwrSyncIdle.get(), 1)
            self.assertEqual(tx.PwrSyncStaticLevels.get(), 0)
            tx.setPowerSync(False)
            self.assertEqual(memory.values[0x80], 0)
            self.assertIn(0x88, memory.reads)

    def test_profile_read_error_does_not_write(self):
        with timing(7) as (tx, memory):
            memory.fail = 0x88
            with self.assertRaises(Exception):
                tx.setPowerSync(False)
            self.assertFalse(memory.writes)

    def test_cache_only_staging_uses_cached_profile_without_transactions(self):
        with timing(7) as (tx, memory):
            self.assertEqual(tx.PwrSyncStaticLevels.get(), 7)
            memory.reads.clear()
            tx.setPowerSync(False, write=False)
            self.assertFalse(memory.writes or memory.reads)
            self.assertEqual([v.get(read=False) for v in (tx.PwrSyncA, tx.PwrSyncB, tx.PwrSyncC)], [1, 1, 1])

    def test_group_callback_handles_mixed_board_profiles(self):
        tree = ast.parse((ROOT/'software/python/warm_tdm_api/_Group.py').read_text())
        callback = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == '_set_ps_synch')
        with ExitStack() as stack:
            pairs = [stack.enter_context(timing(6)), stack.enter_context(timing(7)),
                     stack.enter_context(timing(4, bicep=False))]
            namespace = {'_timing_tx': [tx for tx, _ in pairs]}
            exec(compile(ast.Module(body=[callback], type_ignores=[]), '<Group callback>', 'exec'), namespace)
            for sync in (True, False):
                namespace['_set_ps_synch'](value=sync, write=True)
                for (_, memory), static in zip(pairs, (0x14, 0x15, 0)):
                    self.assertEqual(memory.values[0x80], 0x2A if sync else static)
                    self.assertEqual(bool(memory.values[0x1C] & 2), sync)
                    self.assertFalse(memory.invalid)


if __name__ == '__main__':
    unittest.main(verbosity=2)
