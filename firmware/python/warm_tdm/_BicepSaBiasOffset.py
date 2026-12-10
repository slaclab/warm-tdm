#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
import numpy as np
import pyrogue as pr


class BicepSaBiasOffset(pr.Device):
    """SYNC1 channels 0..7 bias, 8..15 offset; negative legs are analog inversions."""

    def __init__(self, dac, frontEnd, **kwargs):
        super().__init__(**kwargs)
        self._dac = dac
        for i in range(8):
            amp = frontEnd.Channel[i].SAAmp
            bias = dac.DacVoltage[i]
            offset = dac.DacVoltage[i+8]

            self.add(pr.LinkVariable(
                name = f'BiasVoltage[{i}]',
                variable = bias,
                units = 'V',
                description = 'SA bias DAC voltage; the amplifier drives +V and -V'))

            self.add(pr.LinkVariable(
                name = f'BiasCurrent[{i}]',
                units = 'uA',
                disp = '{:0.3f}',
                dependencies = [bias, amp.CableR, amp.BIAS_SHUNT_R],
                linkedGet = lambda read, node=bias, model=amp: model.saBiasCurrent(node.get(read=read))*1e6,
                linkedSet = lambda value, write, node=bias, model=amp:
                    node.set(model.saBiasDacVoltage(value*1e-6)[0], write=write)))

            self.add(pr.LinkVariable(
                name = f'OffsetVoltage[{i}]',
                variable = offset,
                units = 'V',
                description = 'SA offset DAC voltage; the amplifier drives +V and -V'))

            self.add(pr.LinkVariable(
                name = f'OffsetVoltageP[{i}]',
                variable = offset,
                units = 'V',
                hidden = True))

            self.add(pr.LinkVariable(
                name = f'OffsetVoltageN[{i}]',
                mode = 'RO',
                units = 'V',
                hidden = True,
                dependencies = [offset],
                linkedGet = lambda read, node=offset: -node.get(read=read)))

        self.add(pr.LinkVariable(
            name = 'OffsetVoltageArray',
            hidden = True,
            groups = ['NoConfig'],
            dependencies = list(self.OffsetVoltage.values()),
            linkedGet = lambda read, index: self._offsets(read, index, 1)))

        self.add(pr.LinkVariable(
            name = 'OffsetVoltagePArray',
            hidden = True,
            groups = ['NoConfig'],
            dependencies = list(self.OffsetVoltageP.values()),
            linkedGet = lambda read, index: self._offsets(read, index, 1)))

        self.add(pr.LinkVariable(
            name = 'OffsetVoltageNArray',
            mode = 'RO',
            hidden = True,
            groups = ['NoConfig'],
            dependencies = list(self.OffsetVoltageN.values()),
            linkedGet = lambda read, index: self._offsets(read, index, -1)))

        @self.command()
        def SetAllVoltage(arg):
            for i in range(8):
                self.BiasVoltage[i].set(arg, write=False)
                self.OffsetVoltage[i].set(arg, write=False)
            self._dac.writeAndVerifyBlocks()

    def _offsets(self, read, index, sign):
        if index != -1:
            return sign*self.OffsetVoltage[index].get(read=read)
        return sign*np.array([node.get(read=read) for node in self.OffsetVoltage.values()])
