#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
import pyrogue as pr

import surf
import surf.protocols.ssi

import warm_tdm

class BicepRowBoard(pr.Device):
    def __init__(self, frontEndClass=None, num_wafers=1, num_row_selects=32,
                 num_chip_selects=0, rows=128, ethPresent=False, pacShunts=None,
                 localThermistorCalibration=None, feThermistorCalibration=None,
                 **kwargs):
        super().__init__(**kwargs)

        self.forceCheckEach = True

        if frontEndClass is None:
            frontEndClass = warm_tdm.BicepRowFeb

        self.add(frontEndClass(
            name = 'AnalogFrontEnd'))

        self.add(warm_tdm.WarmTdmCore(
            name = 'WarmTdmCore',
            boardType = 'Bicep',
            pacShunts = pacShunts,
            localThermistorCalibration = localThermistorCalibration,
            feThermistorCalibration = feThermistorCalibration,
            offset = 0x00000000,
            expand = True,
            disable_timing_tx = True,
            ethPresent = ethPresent))

        self.add(surf.protocols.ssi.SsiPrbsRx(
            enabled = False,
            hidden = True,
            offset = 0xC0200000))

        self.add(surf.protocols.ssi.SsiPrbsTx(
            enabled = False,
            hidden = True,
            offset = 0xC0201000))

        self.add(warm_tdm.RowDacDriver(
            name = 'RowDacDriver',
            offset = 0xC100_0000,
            frontEnd = self.AnalogFrontEnd,
            rows = rows,
            expand = True))

        @self.command()
        def ZeroFastDacs():
            # Explicit manual zeroing of all 32 physical outputs outside a run.
            # Power-up initialization and output arming remain owned by the
            # Bicep startup controller; this command does not request power.
            driver = self.RowDacDriver
            driver.Mode.set(1, write=True)
            fasOff = driver.FasOff
            fasOff.Current.set(value=[0.0] * len(fasOff.amps), index=-1, write=True)
