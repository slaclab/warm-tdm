# -----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
# -----------------------------------------------------------------------------
"""Export numerical comparisons from the two mesh runs in the current directory."""

import csv
import json
from pathlib import Path

from copper import amps, c, jobs
from sensitivity import at


def results(where):
    return {n: json.loads((Path(where) / (n + ".json")).read_text()) for n in jobs}


R = results("fine")
B = results("base")


def rec(n):
    return R[n]["Req"]


def tabfile(name, data):
    with open(name + ".csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        for row in data:
            w.writerow([round(k, 6) if isinstance(k, float) else k for k in row])


rows = [
    [
        "net",
        "group",
        "source",
        "plane",
        "plane_contacts",
        "total_A",
        "weighted_mOhm",
        "weighted_mV",
        "max_endpoint_mV",
        "coarse_mOhm",
        "trace_grid_mm",
        "plane_grid_mm",
        "loads",
    ]
]
endpoints = [
    [
        "net",
        "source",
        "terminal",
        "share",
        "total_A",
        "mixed_mV_per_total_A",
        "mixed_mV",
        "single_load_mOhm",
    ]
]
for n, r in R.items():
    a = r["amp"]
    rows.append(
        [
            n,
            r["group"],
            r["source"],
            r["layer"],
            r["vias"],
            a,
            rec(n),
            r["drop"],
            a * max(r["Rmix"]) if a else None,
            B[n]["Req"],
            r["mesh"],
            r["plane_mesh"] if r["layer"] != "local" else None,
            " ".join(r["load"]),
        ]
    )
    for k, w, x, y in zip(r["load"], r["weights"], r["Rmix"], r["Rsingle"]):
        endpoints.append([n, r["source"], k, w, a, x, a * x if a else None, y])
ground = json.loads(Path("ground-0.24.json").read_text())["R"]
tabfile("nets", rows)
tabfile("terminals", endpoints)
tabfile(
    "ground",
    [["regions", "L2_mOhm", "L4_mOhm", "L6_mOhm", "L8_mOhm", "ideal_parallel_mOhm"]]
    + [[k, *v] for k, v in ground.items()],
)
rails = ["P1.0VD", "P1.8VD", "P3.3VD", "P3.5VA", "P2.0VA", "P5.3VA"]
loads = [1.88, 0.568, 1, 1.49, 0.513, 1.50]
bucks = [
    [
        "rail",
        "load",
        "A",
        "SW_Cu_DC_equiv_mV",
        "L11_to_FB8_Cu_mV",
        "FB8_to_R239_Cu_mV",
        "R239_to_R197_Cu_mV",
        "tap_to_R197_Cu_mV",
        "shunt_mV",
        "shunt_to_terminal_Cu_mV",
        "tap_to_terminal_excl_link_mV",
        "C00_est_A",
        "at_C00_est_mV",
    ]
]
for h, n, a, est in zip("ABCDEF", rails, amps, loads):
    r = R[n]
    s = "NetC191" + h + "_1"
    f = a * rec(s)
    g = a * rec("NetR197" + h + "_1")
    post = f + g - a * at(s, "R200" + h, 2)
    for k, x in zip(r["load"], r["Rmix"]):
        full = post + a * (25 + x)
        bucks.append(
            [
                n,
                k,
                a,
                a * rec("NetL11" + h + "_1"),
                a * rec("VOUT_INT" + h),
                f,
                g,
                post,
                25 * a,
                x * a,
                full,
                est,
                full * est / a,
            ]
        )
tabfile("buck-budget", bucks)
picks = [
    ("P1.0VD", "TP9A", "C77"),
    ("P1.8VD", "TP9B", "C90"),
    ("P3.3VD", "TP9C", "C168"),
    ("P3.5VA", "TP9D", "C221B"),
    ("P2.0VA", "TP9E", "C221C"),
    ("P5.3VA", "TP9F", "C150"),
    ("AUX_3.3V", "R187", "C145"),
    ("12VA", "TP8A", "C203F"),
    ("12VD", "TP8B", "C203C"),
    ("P1.2V_MGT", "TP13A", "C102"),
    ("P1.8VA", "TP13C", "C60"),
    ("P3.3VA", "TP13B", "C107"),
    ("P3.3VAD", "FB5", "C72I"),
    ("P1.8VAD", "FB7", "C65"),
    ("P1.0V_MGT", "FB6", "C99"),
    ("N3.3VA", "TP11", "C49A"),
    ("N5.3VA", "R251", "C151"),
]
probes = [
    [
        "net",
        "source_probe",
        "source_layer",
        "source_x_mm",
        "source_y_mm",
        "load_probe",
        "load_layer",
        "load_x_mm",
        "load_y_mm",
        "mixed_mV_per_total_A",
        "total_A",
        "abs_mV",
    ]
]


def pad(n, t):
    k = next(k for k, s in c[t].items() if s[0] == n)
    return [t + "." + k, *c[t][k][1:]], at(n, t, k)


for n, a, b in picks:
    u, p = pad(n, a)
    v, q = pad(n, b)
    amp = R[n]["amp"]
    probes.append([n, *u, *v, q - p, amp, (q - p) * amp if amp else None])
tabfile("probes", probes)
