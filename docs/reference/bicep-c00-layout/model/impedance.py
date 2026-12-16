# -----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
# -----------------------------------------------------------------------------
"""Reproduce the C00 odd-mode impedance screen in section 4 of the layout review."""

import csv
import sys

import numpy as np
import scipy.sparse as sparse
from scipy.sparse.linalg import spsolve


def capacitance(inner, width, height, thickness, gap, dk, resolution):
    """Normalized capacitance of one half of a symmetric differential pair."""
    def grid(edges):
        # Include conductor and material boundaries even on the coarsest mesh.
        samples = [np.linspace(a, b, max(1, round((b - a) * resolution)) + 1)[1:]
                   for a, b in zip(edges, edges[1:])]
        return np.r_[0, np.concatenate(samples)]

    x = grid([0, gap / 2, gap / 2 + width, 19])
    top = height + thickness
    y = grid([0, height, top, top + height] if inner else
             [0, height, height + 0.4, top, top + 0.4, 18])
    xx, yy = np.meshgrid(x, y)
    index = np.arange(xx.size).reshape(xx.shape)
    trace = ((xx >= gap / 2) & (xx <= gap / 2 + width)
             & (yy >= height) & (yy <= top))
    # Odd mode places a virtual ground at x = 0. Hold the trace at 1 V.
    fixed = (xx == 0) | (yy == 0) | (xx == 19) | (yy == y[-1]) | trace
    above_trace = (xx[:-1, :-1] >= gap / 2) & (xx[:-1, :-1] < gap / 2 + width)
    mask_top = height + 0.4 + np.where(above_trace, thickness, 0)
    cell_y = yy[:-1, :-1] + np.diff(y)[:, None] / 2
    eps = np.where(inner | (cell_y < mask_top), dk, 1)

    # Each edge has contributions from the dielectric cells on either side.
    a = np.r_[index[:, :-1].ravel(), index[:-1, :].ravel()]
    b = np.r_[index[:, 1:].ravel(), index[1:, :].ravel()]
    gy = eps * np.diff(y)[:, None] / np.diff(x)
    gx = eps * np.diff(x) / np.diff(y)[:, None]
    horizontal = np.pad(gy, ((1, 0), (0, 0))) + np.pad(gy, ((0, 1), (0, 0)))
    vertical = np.pad(gx, ((0, 0), (1, 0))) + np.pad(gx, ((0, 0), (0, 1)))
    g = np.r_[horizontal.ravel(), vertical.ravel()] / 2
    matrix = sparse.coo_matrix(
        (np.r_[g, g, -g, -g], (np.r_[a, b, a, b], np.r_[a, b, b, a])),
        shape=(index.size, index.size),
    ).tocsr()
    voltage = trace.ravel().astype(float)
    free = ~fixed.ravel()
    voltage[free] = spsolve(matrix[free][:, free], -(matrix @ voltage)[free])
    return voltage @ (matrix @ voltage)


def main():
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('section case w_mil h_mil t_mil gap_mil Dk cells_per_mil Zd_ohm ps_per_mm'.split())
    for inner in (True, False):
        # Two nominal resolutions and two combined sensitivity cases.
        for case, resolution in [(0, 6), (0, 12), (1, 8), (-1, 8)]:
            width = (3.8 if inner else 4) + case * 0.2
            height = (4 if inner else 3) * (1 - 0.1 * case)
            thickness = (0.689 if inner else 1.378) * (1 + 0.1 * case)
            gap = 5 - 0.2 * case
            dk = 3.5 + 0.2 * case
            geometry = (inner, width, height, thickness, gap)
            air = capacitance(*geometry, 1, resolution)
            loaded = capacitance(*geometry, dk, resolution)
            writer.writerow(['inner' if inner else 'outer', case, width, height, thickness,
                             gap, dk, resolution, 2 * 376.73 / np.sqrt(loaded * air),
                             np.sqrt(loaded / air) / 0.299792458])


if __name__ == '__main__':
    main()
