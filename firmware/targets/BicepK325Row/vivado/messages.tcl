# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.

# Ruckus loads this override after its defaults, including before bitstream
# generation. Require assigned pins, I/O standards and configuration voltage.
set_property SEVERITY Error [get_drc_checks {NSTD-1 UCIO-1 CFGBVS-1}]
