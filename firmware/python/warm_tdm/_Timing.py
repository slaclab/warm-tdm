#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
import pyrogue as pr


import warm_tdm

class Timing(pr.Device):
    def __init__(self, disable_tx=False, *, boardType='Rev1', **kwargs):
        super().__init__(**kwargs)

        self.add(warm_tdm.TimingRx(
            offset = 0x00000))

        self.add(warm_tdm.TimingTx(
            boardType=boardType,
            enabled = not disable_tx,
            offset = 0x10000))
