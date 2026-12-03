#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
import math

import pyrogue as pr


class BicepSlowSq1Bias(pr.Device):
    """DAC voltages for the optional slow SQ1 path, disconnected in the drawn population."""

    def __init__(self, dac, **kwargs):
        super().__init__(**kwargs)
        self._dac = dac
        for i in range(8):
            self.add(pr.LinkVariable(
                name = f'VoltageP[{i}]',
                variable = dac.DacVoltage[i],
                units = 'V'))

            self.add(pr.LinkVariable(
                name = f'VoltageN[{i}]',
                variable = dac.DacVoltage[i+8],
                units = 'V'))

            self.add(pr.LinkVariable(
                name = f'Voltage[{i}]',
                units = 'V',
                description = 'P minus N DAC voltage; does not select the fitted signal path',
                dependencies = [dac.DacVoltage[i], dac.DacVoltage[i+8]],
                linkedGet = lambda read, ch=i: self.VoltageP[ch].get(read=read)-self.VoltageN[ch].get(read=read),
                linkedSet = lambda value, write, ch=i: self._setVoltage(ch, value, write)))

    def _setVoltage(self, channel, value, write):
        if not math.isfinite(value) or not -2.5 <= value <= 2.5:
            raise ValueError('Slow SQ1 differential voltage must be between -2.5 and 2.5 V')
        # Clear the opposite leg first when changing polarity.
        if value >= 0:
            self.VoltageN[channel].set(0, write=write)
            self.VoltageP[channel].set(value, write=write)
        else:
            self.VoltageP[channel].set(0, write=write)
            self.VoltageN[channel].set(-value, write=write)
