#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
import math

import pyrogue as pr


class BicepTesBias(pr.Device):
    """Eight onboard AD5542s, positive unipolar outputs and active-high high-current relays."""

    def __init__(self, frontEnd, **kwargs):
        super().__init__(**kwargs)

        self.add(pr.RemoteVariable(
            name = 'LDAC_L',
            offset = 0x104,
            bitSize = 1,
            base = pr.Bool,
            value = True,
            hidden = True,
            bulkOpEn = False,
            groups = ['NoConfig', 'NoState', 'NoStream']))

        for i in range(8):
            amp = frontEnd.Channel[i].TesBiasAmp

            self.add(pr.RemoteVariable(
                name = f'Dac[{i}]',
                offset = 0x1000+4*i,
                bitSize = 16,
                base = pr.UInt))

            self.add(pr.RemoteVariable(
                name = f'Delatch[{i}]',
                offset = 0x100,
                bitOffset = i,
                bitSize = 1,
                base = pr.Bool,
                description = 'Energize relay to parallel 412 ohm with 1.24 kohm; filters remain in circuit'))

            self.add(pr.LinkVariable(
                name = f'DacVoltage[{i}]',
                units = 'V',
                disp = '{:0.6f}',
                dependencies = [self.Dac[i]],
                linkedGet = lambda read, ch=i: 2.5*self.Dac[ch].get(read=read)/65536,
                linkedSet = lambda value, write, ch=i: self.Dac[ch].set(self._code(value), write=write)))

            self.add(pr.LinkVariable(
                name = f'BiasCurrent[{i}]',
                units = 'uA',
                disp = '{:0.3f}',
                dependencies = [self.DacVoltage[i], self.Delatch[i], amp.GainR, amp.DelatchR,
                                amp.FilterR, amp.CableR, amp.OutputLimit],
                linkedGet = lambda read, ch=i, model=amp: model.dacToOutCurrent(
                    self.DacVoltage[ch].get(read=read), self.Delatch[ch].get(read=read)),
                linkedSet = lambda value, write, ch=i, model=amp: self.DacVoltage[ch].set(
                    model.outCurrentToDac(value, self.Delatch[ch].value()), write=write)))

    @staticmethod
    def _code(voltage):
        if not math.isfinite(voltage) or not 0 <= voltage <= 2.5:
            raise ValueError('TES DAC voltage must be between 0 and 2.5 V')
        return min(65535, round(voltage*65536/2.5))

    def writeBlocks(self, *, variable=None, **kwargs):
        # Finish every serial write before pulsing the shared load. A failed
        # transfer must not load a partially staged set of DAC values.
        super().writeBlocks(variable=variable, **kwargs)
        if variable is None or variable in self.Dac.values():
            self.checkBlocks(recurse=False)
            self.LDAC_L.set(False)
            self.LDAC_L.set(True)
