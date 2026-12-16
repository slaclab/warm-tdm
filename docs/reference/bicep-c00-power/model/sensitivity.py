# -----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
# -----------------------------------------------------------------------------
import json
from pathlib import Path

import numpy as np
from copper import c, solve


def at(n, r, p, loc="fine"):
    nn, j, u, w = c[r][str(p)]
    assert n == nn
    with np.load(loc + "/" + n + ".npz") as m:
        x, y, v = [m[k + str(j)] for k in "xyv"]
        dist = (x - u) ** 2 + (y - w) ** 2
        assert dist.min() < 0.01
        return float(v[np.argmin(dist)])


if __name__ == "__main__":
    out = []
    for scale in (0.36, 0.54, 0.76):
        for n in ("NetL11A_1", "VOUT_INTA", "NetC191A_1", "NetR197A_1", "P1.0VD"):
            r = solve(n, 0.04 if n == "P1.0VD" else 0.0127, 0.12, "test", scale)
            tap = at(n, "R200A", 2, "test") if n == "NetC191A_1" else 0
            out.append((n, scale, r["Req"], tap))
            print(*out[-1], flush=True)
    for n in (
        "NetL11A_1",
        "NetL11B_1",
        "NetL11C_1",
        "NetL11D_1",
        "NetL11E_1",
        "NetL11F_1",
        "P1.8V_MGT",
        "VDD_156",
        "VCCADC",
        "GNDADC",
    ):
        r = solve(n, 0.01016, 0.12, "test", 0.54)
        out.append((n, 0.54, r["Req"], 0))
        print(*out[-1], flush=True)
    Path("sensitivity.json").write_text(json.dumps(out, indent=2))
