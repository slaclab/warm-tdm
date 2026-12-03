#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
import pyrogue as pr

from ._Amplifiers import FastDacAmplifierDiff
from ._FrontEnds import FrontEndDevice


class BicepRowAmplifier(FastDacAmplifierDiff):
    """Nominal DC model of the row FEB, including output bleeders (ROW p9).

    CableR is the external differential loop resistance. Capacitors, amplifier
    limits and component tolerances are not modeled.
    """

    def __init__(self, **kwargs):
        defaults = {
            'InputR': 100.0,
            'FbR': 402.0,
            'FilterR': 3*49.9,
            'ShuntR': 1.0e3,
            'LoadR': 24.9,
            'FSADJ': 2.0e3,
        }
        defaults.update(kwargs.pop('defaults', {}))
        super().__init__(dacReference=1.25, defaults=defaults, **kwargs)

        self.add(pr.LocalVariable(
            name = 'BleedR',
            description = 'Resistance from each output to ground after the series resistors',
            value = 49.9e3,
            units = 'Ohm'))

        self.OutR.addDependency(self.BleedR)
        self.MaxCurrent.addDependency(self.BleedR)
        self.MinCurrent.addDependency(self.BleedR)
        self.CurrentPerLsb.addDependency(self.BleedR)

    def rout(self):
        # The external loop is in parallel with the two bleeders in series.
        # Return V_amplifier_diff / I_external, including their current draw.
        series = self.FilterR.value() + self.ShuntR.value()
        return 2*series + self.CableR.value()*(1 + series/self.BleedR.value())


class BicepRowFeb(FrontEndDevice):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        # Physical RS numbering; the carrier-DAC permutation belongs to RTL.
        for i in range(32):
            self.add(BicepRowAmplifier(
                name = f'Amp[{i}]',
                guiGroup = 'Amp_',
                hidden = False))
