#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
from datetime import datetime, timezone
import threading

import pyrogue as pr


class BoardMonitor(pr.Device):
    """Explicit BICEP measurement snapshots using the existing sensor drivers."""

    def __init__(self, *, xadc, boardTemp, tmp451, pac1954, **kwargs):
        super().__init__(**kwargs)

        self._xadc = xadc
        self._tmp451 = tmp451
        self._pac1954 = tuple(pac1954)
        self._readLock = threading.RLock()
        self._measurements = []

        self.add(pr.LocalVariable(
            name        = 'SnapshotValid',
            description = 'True after a complete successful ReadMeasurements; '
                          'false during a read or after failure.',
            value       = False,
            mode        = 'RO',
            groups      = ['NoConfig']))

        self.add(pr.LocalVariable(
            name        = 'LastUpdate',
            description = 'UTC completion time of the last successful snapshot.',
            value       = '',
            mode        = 'RO',
            groups      = ['NoConfig']))

        self.add(pr.LocalVariable(
            name        = 'LastError',
            description = 'Error from the last failed snapshot; cleared on success.',
            value       = '',
            mode        = 'RO',
            groups      = ['NoConfig']))

        self.add(pr.Device(
            name = 'Temperatures'))

        for source in boardTemp.variables.values():
            if isinstance(source, pr.LinkVariable):
                self._addMeasurement(
                    self.Temperatures, source.name, source,
                    units='V' if 'Voltage' in source.name else 'degC')

        self.add(pr.Device(
            name = 'FpgaSupplies'))

        for name in ('VccInt', 'VccAux', 'VccBram'):
            self._addMeasurement(self.FpgaSupplies, name, xadc.nodes[name])

        for chipIndex, monitor in enumerate(self._pac1954):
            for channel in range(4):
                railIndex = 4 * chipIndex + channel

                self.add(pr.Device(
                    name        = f'Rails[{railIndex}]',
                    description = f'{monitor.name} channel {channel + 1}'))

                rail = self.Rails[railIndex]

                rail.add(pr.LocalVariable(
                    name   = 'RailName',
                    value  = monitor.RailName[channel].get(read=False),
                    mode   = 'RO',
                    groups = ['NoConfig']))

                for name in ('BusVoltage', 'SenseVoltage', 'Current', 'Power'):
                    self._addMeasurement(rail, name, monitor.nodes[f'{name}[{channel}]'])

        @self.command()
        def ReadMeasurements():
            """Refresh all sources and publish a complete board snapshot."""
            return self.readMeasurements()

    def _addMeasurement(self, device, name, source, units=None):
        device.add(pr.LocalVariable(
            name        = name,
            description = f'Snapshot of {source.name}; '
                          'execute BoardMonitor.ReadMeasurements to update.',
            value       = float('nan'),
            mode        = 'RO',
            units       = units or source.units,
            disp        = '{:0.6g}',
            groups      = ['NoConfig']))

        self._measurements.append((device.nodes[name], source))

    def readMeasurements(self):
        with self._readLock:
            self.SnapshotValid.set(False)

            try:
                for source in (*self._pac1954, self._tmp451, self._xadc):
                    if source.enable.get() is not True:
                        raise RuntimeError(f'{source.path} is disabled; cannot refresh board measurements')

                # Each driver owns its protocol-specific refresh and byte pairing.
                # Do not read alert registers or apply pending configuration.
                for monitor in self._pac1954:
                    monitor.ReadMeasurements()

                self._tmp451.ReadTemperatures()

                for name in ('Temperature', 'VccInt', 'VccAux', 'VccBram'):
                    self._xadc.nodes[name].get(read=True)

                for node in self._xadc.Aux.values():
                    node.get(read=True)

                # Evaluate every conversion before publishing any new values.
                values = [(node, source.get(read=False)) for node, source in self._measurements]

                for node, value in values:
                    node.set(value)

                self.LastUpdate.set(datetime.now(timezone.utc).isoformat())
                self.LastError.set('')
                self.SnapshotValid.set(True)

            except Exception as error:
                self.LastError.set(str(error))
                raise

            def snapshot(device):
                return {
                    node.name: node.get(read=False)
                    for node in device.variables.values()
                    if node.name != 'enable'
                }

            return dict(
                temperatures=snapshot(self.Temperatures),
                fpgaSupplies=snapshot(self.FpgaSupplies),
                rails=[snapshot(rail) for rail in self.Rails.values()])
