#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
import math

import pyrogue as pr

from ._Amplifiers import FEAmplifier4, FastDacAmplifierDiff
from ._FrontEnds import FrontEndDevice


class BicepSaAmplifier(FEAmplifier4):
    """COL p19 receive/bias network and FPGA p28 ADC driver."""

    def __init__(self, **kwargs):
        defaults = {'RF3': 3.65e3}
        defaults.update(kwargs.pop('defaults', {}))
        super().__init__(defaults=defaults, **kwargs)

    def ampVin(self, vadc, voffsetP, voffsetN=None):
        if voffsetN is None:
            voffsetN = -voffsetP
        return self.sa_bias_func(vadc/2, -vadc/2, voffsetP, voffsetN)


class BicepTesBiasAmp(pr.Device):
    """COL p67: direct R253 path, positive P-to-N current, no filter bypass.

    The model assumes the drawn onboard routing (R254 not fitted). OutputLimit
    is an ideal compliance ceiling, not a measured amplifier swing guarantee.
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.add(pr.LocalVariable(
            name = 'Type',
            value = self.__class__.__name__,
            mode = 'RO'))

        self.add(pr.LocalVariable(
            name = 'GainR',
            value = 1.24e3,
            units = 'Ohm'))

        self.add(pr.LocalVariable(
            name = 'DelatchR',
            value = 412.0,
            units = 'Ohm'))

        self.add(pr.LocalVariable(
            name = 'FilterR',
            description = 'Five series resistors per output leg',
            value = 500.0,
            units = 'Ohm'))

        self.add(pr.LocalVariable(
            name = 'CableR',
            description = 'External loop resistance; configure for the installation',
            value = 120.0,
            units = 'Ohm'))

        self.add(pr.LocalVariable(
            name = 'OutputLimit',
            description = 'Ideal positive output ceiling; allow measured headroom here',
            value = 5.0,
            units = 'V'))

    def gainResistance(self, delatch):
        resistance = self.GainR.value()
        if delatch:
            resistance = 1 / (1/resistance + 1/self.DelatchR.value())
        return resistance

    def maxCurrent(self, delatch):
        resistance = self.gainResistance(delatch)
        load = 2*self.FilterR.value() + self.CableR.value()
        return 1e6 * min(2.5*(65535/65536)/(2*resistance),
                         self.OutputLimit.value()/(resistance + load))

    def dacToOutCurrent(self, voltage, delatch):
        current = 1e6 * voltage / (2*self.gainResistance(delatch))
        return min(current, self.maxCurrent(delatch))

    def outCurrentToDac(self, current, delatch):
        if not math.isfinite(current) or not 0 <= current <= self.maxCurrent(delatch):
            raise ValueError('TES current exceeds the positive DAC/compliance range')
        return current * 1e-6 * 2*self.gainResistance(delatch)


class BicepColumnFebChannel(FrontEndDevice):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.add(BicepSaAmplifier(
            name = 'SAAmp'))

        # User-selected schematic-note values, per leg (COL pp75-98).
        # Carrier termination is 24.9 ohm; FEB's extra loads are DNL.
        self.add(FastDacAmplifierDiff(
            name = 'SAFbAmp',
            dacReference = 1.25,
            defaults = {
                'Invert': False,
                'InputR': 100.0,
                'FbR': 402.0,
                'ShuntR': 3.48e3}))

        self.add(FastDacAmplifierDiff(
            name = 'SQ1FbAmp',
            dacReference = 1.25,
            defaults = {
                'Invert': False,
                'InputR': 100.0,
                'FbR': 402.0,
                'ShuntR': 1.0e3}))

        self.add(FastDacAmplifierDiff(
            name = 'SQ1BiasAmp',
            dacReference = 1.25,
            defaults = {
                'Invert': False,
                'InputR': 100.0,
                'FbR': 402.0,
                'ShuntR': 4.99e3}))

        self.add(BicepTesBiasAmp(
            name = 'TesBiasAmp'))


class BicepColumnFeb(FrontEndDevice):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.add(pr.LocalVariable(
            name = 'Sq1BiasSource',
            value = 'Fast',
            mode = 'RO',
            description = 'Drawn resistor population: R238/R239 fitted, R236/R237 DNL; no runtime mux'))

        for i in range(8):
            self.add(BicepColumnFebChannel(
                name = f'Channel[{i}]'))
