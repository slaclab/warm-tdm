#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
import pyrogue as pr

import warm_tdm

class WarmTdmCore(pr.Device):
    def __init__(self, local_therm_channels=None, fe_therm_channels=None,
                 disable_timing_tx=False, ethPresent=True, *, bicep=False,
                 pacShunts=None, localThermistorCalibration=None,
                 feThermistorCalibration=None, **kwargs):
        super().__init__(**kwargs)

        self.add(warm_tdm.WarmTdmCommon(
            offset = 0x00000000,
            expand = True,
            bicep=bicep,
            pacShunts=pacShunts,
            localThermistorCalibration=localThermistorCalibration,
            feThermistorCalibration=feThermistorCalibration,
            local_therm_channels=local_therm_channels,
            fe_therm_channels=fe_therm_channels))

        self.add(warm_tdm.Timing(
            offset = 0x01000000,
            disable_tx = disable_timing_tx,
            bicep=bicep,
            expand = True))

        self.add(warm_tdm.ComCore(
            offset = 0xA0000000,
            ethPresent = ethPresent,
            expand = True))
