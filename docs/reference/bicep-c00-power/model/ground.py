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
import scipy.ndimage as ndi
import scipy.sparse as sp
import scipy.sparse.linalg as spl
from copper import c, drills, plane_grid, xt, yt
from scipy.spatial import cKDTree


# Select the local cluster of four plated ground holes nearest the GND pad centroid.
def ground(d):
    a = drills("GND")[:, :2]
    terminals = ["U26", "U29A", "U1", "U9", "J6", "U35", "J8"]
    pairs = [
        ("U26", "U1"),
        ("U29A", "U1"),
        ("U26", "U29A"),
        ("U26", "U9"),
        ("U26", "J6"),
        ("U35", "J6"),
        ("J8", "U29A"),
    ]
    loc = {}
    for t in terminals:
        center = np.mean([p[2:] for p in c[t].values() if p[0] == "GND"], axis=0)
        loc[t] = a[cKDTree(a).query(center, 4)[1]]
    out = {}
    for j in (2, 4, 6, 8):
        _x, _y, m, _ = plane_grid("GND", j, d)
        labels, _ = ndi.label(m)
        m = labels == np.argmax(np.bincount(labels.ravel())[1:]) + 1
        idx = np.full(m.shape, -1, np.int32)
        idx[m] = np.arange(m.sum())
        u = []
        v = []
        for s, t in ((idx[1:], idx[:-1]), (idx[:, 1:], idx[:, :-1])):
            ok = (s >= 0) & (t >= 0)
            u.append(s[ok])
            v.append(t[ok])
        W = sp.csr_matrix(
            (np.full(sum(map(len, u)), 2.0), (np.concatenate(u), np.concatenate(v))),
            shape=(m.sum(), m.sum()),
        )
        W = W + W.T
        assert sp.csgraph.connected_components(W, directed=False)[0] == 1
        L = sp.diags(np.asarray(W.sum(1)).ravel(), format="csr") - W
        lu = spl.splu(L[1:, 1:].tocsc())
        b = {}
        for t, xy in loc.items():
            i, k = np.rint((xy - [xt, yt]) / d).astype(int).T
            b[t] = idx[i, k] - 1
            assert min(b[t]) >= 0
        for t, q in pairs:
            e = np.zeros(m.sum() - 1)
            np.add.at(e, b[t], 0.25)
            np.add.at(e, b[q], -0.25)
            out.setdefault(t + "-" + q, []).append(float(lu.solve(e) @ e))
        del lu, L, W
        print(j, d, flush=True)
    for v in out.values():
        v.append(1 / sum(1 / np.array(v)))
    print(out, flush=True)
    Path(f"ground-{d}.json").write_text(
        json.dumps(
            {"R": out, "holes": {k: v.tolist() for k, v in loc.items()}}, indent=2
        )
    )


if __name__ == "__main__":
    for d in (0.32, 0.24):
        ground(d)
