#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
import pyrogue as pr


class _MonitorGroup(pr.Device):
    """Read a view's source blocks once each, including nested view groups."""

    def _dependencyBlocks(self, recurse):
        blocks = []

        for variable in self.variables.values():
            if isinstance(variable, pr.LinkVariable):
                blocks.extend(variable.depBlocks)

        if recurse:
            for device in self.devices.values():
                blocks.extend(device._dependencyBlocks(recurse=True))

        return list(dict.fromkeys(blocks))

    def readAndWaitBlocks(self, recurse=True, variable=None, waitEach=None, *,
                          blocks=None, checkEach=None):
        # ReadDevice targets this view explicitly. Leave recursive readBlocks
        # traversal alone so an ancestor reads each physical device only once.
        if blocks is not None or (variable is not None and not isinstance(variable, pr.LinkVariable)):
            return super().readAndWaitBlocks(
                recurse=recurse, variable=variable, blocks=blocks,
                waitEach=waitEach, checkEach=checkEach)

        if variable is None:
            selected = self._dependencyBlocks(recurse)
        else:
            selected = list(dict.fromkeys(variable.depBlocks))

        deviceBlocks = {}
        for block in selected:
            device = block.variables[0].parent
            _, sourceBlocks = deviceBlocks.setdefault(id(device), (device, []))
            sourceBlocks.append(block)

        # Each source driver owns its acquisition sequence, just as for polls.
        with self.root.updateGroup():
            for device, sourceBlocks in deviceBlocks.values():
                device.readAndWaitBlocks(
                    recurse=False, blocks=sourceBlocks, waitEach=waitEach, checkEach=checkEach)


class BoardMonitor(_MonitorGroup):
    """Live BICEP telemetry linked to the existing sensor drivers."""

    def __init__(self, *, xadc, boardTemp, tmp451, pac1954, **kwargs):
        super().__init__(**kwargs)

        pac1954 = tuple(pac1954)
        self._sources = (*pac1954, tmp451, xadc)

        self.add(_MonitorGroup(
            name = 'Temperatures'))

        for source in boardTemp.variables.values():
            if isinstance(source, pr.LinkVariable):
                self._addMeasurement(
                    self.Temperatures, source.name, source,
                    units='V' if 'Voltage' in source.name else 'degC')

        self.add(_MonitorGroup(
            name = 'FpgaSupplies'))

        for name in ('VccInt', 'VccAux', 'VccBram'):
            self._addMeasurement(self.FpgaSupplies, name, xadc.nodes[name])

        for chipIndex, monitor in enumerate(pac1954):
            for channel in range(4):
                railIndex = 4 * chipIndex + channel

                self.add(_MonitorGroup(
                    name        = f'Rails[{railIndex}]',
                    description = f'{monitor.name} channel {channel + 1}'))

                rail = self.Rails[railIndex]

                rail.add(pr.LinkVariable(
                    name     = 'RailName',
                    variable = monitor.RailName[channel],
                    mode     = 'RO',
                    groups   = ['NoConfig']))

                for name in ('BusVoltage', 'SenseVoltage', 'Current', 'Power'):
                    self._addMeasurement(rail, name, monitor.nodes[f'{name}[{channel}]'])

        @self.command()
        def ReadMeasurements():
            """Refresh each source once and return the current board readings."""
            return self.readMeasurements()

    def _addMeasurement(self, device, name, source, units=None):
        device.add(pr.LinkVariable(
            name        = name,
            description = f'Live view of {source.path}; read=True refreshes the source.',
            variable    = source,
            mode        = 'RO',
            units       = units or source.units,
            disp        = '{:0.6g}',
            groups      = ['NoConfig']))

    def readMeasurements(self):
        for source in self._sources:
            if source.enable.value() is not True:
                raise RuntimeError(f'{source.path} is disabled; cannot read board measurements')

        self.readAndWaitBlocks(recurse=True)

        def values(device):
            return {
                node.name: node.get(read=False)
                for node in device.variables.values()
                if node.name != 'enable'
            }

        return dict(
            temperatures=values(self.Temperatures),
            fpgaSupplies=values(self.FpgaSupplies),
            rails=[values(rail) for rail in self.Rails.values()])
