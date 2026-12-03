#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
"""Compatibility name for the original Rev1 carrier."""
from ._ColumnRev1AwaXeBoard import ColumnRev1AwaXeBoard


class ColumnAwaXeFpgaBoard(ColumnRev1AwaXeBoard):
    """Use ColumnRev1AwaXeBoard for new code; this name preserves existing tree defaults."""
