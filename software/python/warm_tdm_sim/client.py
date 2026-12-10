#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
"""Manifest validation and the independent simulator control connection."""
import json
from pathlib import Path

from .config import digest, resolve


def read_manifest(path):
    return validate_manifest(json.loads(Path(path).read_text()))


def validate_manifest(manifest):
    if type(manifest.get('resolverVersion')) is not int or manifest['resolverVersion'] != 1:
        raise ValueError('Unsupported simulation manifest resolverVersion')
    config = manifest['config']
    source = {k: v for k, v in config.items() if k not in ('endpoints', 'controlPort')}
    if resolve(source) != config or digest(config) != manifest['configDigest']:
        raise ValueError('Simulation manifest configuration is inconsistent')
    identity = {k: v for k, v in manifest.items() if k not in ('buildDigest', 'provenance')}
    if digest(identity) != manifest['buildDigest']:
        raise ValueError('Simulation manifest identity is inconsistent')
    return manifest


def check_identity(manifest, live_digest):
    if manifest['buildDigest'] != live_digest:
        raise RuntimeError('Running simulator identity does not match the manifest; no DUT initialization was performed')


class SimulationSession:
    """Keep fault injection outside the production tree/address space.

    Each action records the simulator's 10-ns tick counter. Bit 0..10 masks
    rails, bit 11 interrupts the received timing clock, bit 12 NACKs sensors,
    bit 13 disconnects PGP RX, and bit 16..31 supplies raw monitor/temperature stimulus.
    """
    def __init__(self, manifest):
        self.manifest = manifest
        self.root = None
        self.actions = []

    def verify(self):
        import pyrogue as pr
        import rogue.interfaces.memory
        if self.root is None:
            root = pr.Root(name='Simulator', pollEn=False, initRead=False, timeout=30)
            transport = rogue.interfaces.memory.TcpClient('localhost', self.manifest['config']['controlPort'])
            root.addInterface(transport)
            device = pr.Device(name='Control', memBase=transport)
            root.add(device)

            device.add(pr.RemoteVariable(
                name = 'Identity',
                offset = 0,
                bitSize = 256,
                mode = 'RO'))

            device.add(pr.RemoteVariable(
                name = 'Ticks',
                offset = 0x20,
                bitSize = 64,
                mode = 'RO'))

            device.add(pr.RemoteVariable(
                name = 'BoardCount',
                offset = 0x28,
                bitSize = 32,
                mode = 'RO'))

            for i in range(len(self.manifest['config']['boards'])):
                device.add(pr.RemoteVariable(
                    name = f'Stimulus[{i}]',
                    offset = 0x100+16*i,
                    bitSize = 32,
                    mode = 'RW',
                    value = 0x19000000))

                device.add(pr.RemoteVariable(
                    name = f'Status[{i}]',
                    offset = 0x104+16*i,
                    bitSize = 32,
                    mode = 'RO'))

                device.add(pr.RemoteVariable(
                    name = f'ConnectorValues[{i}]',
                    description = 'Modeled connector values; see simulation README for units/channel layout',
                    offset = 0x1000+256*i,
                    bitSize = 32,
                    numValues = 64,
                    valueBits = 32,
                    valueStride = 32,
                    base = pr.Int,
                    mode = 'RO'))
            self.root = root
            root.start()
        try:
            self.liveDigest = f'{self.root.Control.Identity.get():064x}'
            check_identity(self.manifest, self.liveDigest)
            if self.root.Control.BoardCount.get() != len(self.manifest['config']['boards']):
                raise RuntimeError('Simulator board count does not match manifest')
        except Exception:
            self.close()
            raise
        return self.liveDigest

    def set_stimulus(self, board, *, rail_fault=0, timing_disable=False, pgp_disable=False, sensor_nack=False, sensor_value=0x1900):
        if self.root is None:
            raise RuntimeError('Verify the simulator before injecting faults')
        if not 0 <= board < len(self.manifest['config']['boards']):
            raise ValueError('Invalid board index')
        if not 0 <= rail_fault < 2048 or not 0 <= sensor_value < 65536:
            raise ValueError('Stimulus exceeds register range')
        word = rail_fault | int(timing_disable) << 11 | int(sensor_nack) << 12 | int(pgp_disable) << 13 | sensor_value << 16
        before = self.root.Control.Ticks.get()
        self.root.Control.Stimulus[board].set(word)
        after = self.root.Control.Ticks.get()
        self.actions.append(dict(ticksBefore=before, ticksAfter=after, board=board, value=word))

    def status(self, board):
        return self.root.Control.Status[board].get()

    def connector_values(self, board):
        return self.root.Control.ConnectorValues[board].get()

    def evidence(self):
        return dict(manifest=self.manifest, liveDigest=self.liveDigest, actions=list(self.actions))

    def close(self):
        if self.root is not None:
            self.root.stop()
            self.root = None
