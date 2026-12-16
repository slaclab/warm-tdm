# -----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
# -----------------------------------------------------------------------------
"""DC resistance model for the C00 A.3 release and December 15 idle capture."""

import functools
import hashlib
import itertools
import json
import math
import os
import re
import sys
import time
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import scipy.ndimage as ndi
import scipy.sparse as sp
import scipy.sparse.linalg as spl
from matplotlib.path import Path as MplPath

# The step, stack, artwork conventions and component choices are release-specific.
archive = Path(os.environ["C00_ZIP"])
with archive.open("rb") as stream:
    if (
        hashlib.file_digest(stream, "sha256").hexdigest()
        != "f1242c65784b26a2201c745f8d90675c351e2cb562caeb41474fc0e22093ba2a"
    ):
        raise SystemExit(
            "C00_ZIP does not match the C00 A.3 release used in this analysis"
        )
z = zipfile.ZipFile(archive)


def names(pattern):
    return [k for k in z.namelist() if re.search(pattern, k, re.IGNORECASE)]


def read(pattern):
    return z.read(names(pattern)[0])


def tx(p):
    return read(p).decode("latin1").replace("\r", "")


def feat(k):
    return tx("/layers/layer_" + str(k) + "_[^/]+/features$")


eda = tx("/eda/data$")

layers = next(l for l in eda.splitlines() if l.startswith("LYR ")).split()[1:]


def net(name):
    return eda.split("\nNET " + name + "\n")[1].split("\n#NET ")[0]


def ids(name):
    return [
        (layers[int(k)], int(i)) for k, i in re.findall(r"FID . (\d+) (\d+)", net(name))
    ]


def feats(s):
    return re.findall(r"^(?:[PLAT] [^\n]+|S [^\n]+\n(?:O[^\n]*\n)+SE)", s, re.MULTILINE)


def syms(s):
    return dict(re.findall(r"^\$(\d+) (\S+)", s, re.MULTILINE))


drilltext = tx("layers/drill_plated.*/features$")
D = feats(drilltext)


@functools.cache
def drills(name):
    ls = D
    return np.array(
        [ls[i].split()[1:4] for k, i in ids(name) if k.startswith("drill_")], float
    )


nets = dict(re.findall(r"#NET (\d+)\nNET ([^\n]+)", eda))
c = defaultdict(dict)
refs = defaultdict(list)
for side, j in [("top", 1), ("bot", 18)]:
    for g in tx(r"layers/comp_\+_" + side + "/components$").split("# CMP ")[1:]:
        ref = g.splitlines()[1].split()[6]
        for l in g.splitlines():
            if l.startswith("TOP "):
                m = l.split()
                n = nets.get(m[6], m[6])
                k = m[-1]
                xy = tuple(map(float, m[2:4]))
                c[ref][k] = (n, j, *xy)
                refs[n].append((ref, k, j, *xy))


@functools.cache
def FS(j):
    return feats(feat(j))


@functools.cache
def SY(j):
    return syms(feat(j))


F = defaultdict(lambda: defaultdict(list))
for section in eda.split("\nNET ")[1:]:
    n = section.split("\n")[0]
    for k, i in re.findall(r"FID . (\d+) (\d+)", section.split("\n#NET ")[0]):
        if m := re.match("layer_([0-9]+)_", layers[int(k)]):
            F[n][int(m[1])].append(int(i))


def get(n, j):
    return [FS(j)[i] for i in F[n][j]]


def rlist(n):
    return " ".join(sorted({r for r, *_ in refs[n] if not r.startswith("C")}))


# Distances in mm. In-plane conductances in inverse milliohms.
PWR = [2, 4, 6, 8, 10, 12, 14, 16, 17]
xt, yt = -298.0, -4.0


def nodes(l):
    return np.array(
        [s.split()[1:3] for s in l.splitlines() if s.startswith(("OB ", "OS "))], float
    )


def dims(s, rot):
    if s.startswith("thr"):
        return ("thr", float(s[3:].split("x")[0]) / 1000, 0)
    typ = re.match("[a-z]+", s)[0]
    w, *tail = map(float, re.findall("[0-9.]+", s))
    h = tail[0] if tail else w
    if int(rot) in (1, 3, 5, 7):
        w, h = h, w
    return typ, w / 1000, h / 1000


def render(j, ls, dx, plane):
    """Rasterize a positive net or subtract all clearances on a negative layer."""
    # Limit allocation on local nets to a small bounding box.
    if plane:
        x = np.arange(xt, 4, dx)
        y = np.arange(yt, 117, dx)
    else:
        coords = np.vstack(
            [
                nodes(l)
                if l[0] == "S"
                else np.array(
                    l.split()[1:5] if l[0] == "L" else l.split()[1:3], float
                ).reshape((-1, 2))
                for l in ls
            ]
        )
        x, y = [
            np.arange(np.floor(low) - 4, np.ceil(high) + 4, dx)
            for low, high in zip(coords.min(0), coords.max(0))
        ]
    a = np.full((len(x), len(y)), plane, bool)

    def sub(x1, y1, x2, y2, pad):
        i = slice(*np.searchsorted(x, [min(x1, x2) - pad, max(x1, x2) + pad + 1e-8]))
        k = slice(*np.searchsorted(y, [min(y1, y2) - pad, max(y1, y2) + pad + 1e-8]))
        return x[i, None], y[None, k], a[i, k]

    def line(u, v, w, h, r, val):
        xx, yy, q = sub(u, v, w, h, r)
        xx = xx - u
        yy = yy - v
        m = w - u
        b = h - v
        t = np.clip((xx * m + yy * b) / (m * m + b * b), 0, 1) if m or b else 0.0
        q[(xx - t * m) ** 2 + (yy - t * b) ** 2 <= r * r] = val

    ss = SY(j)
    pads = {}
    for l in ls:
        f = l.split()
        if f[0] not in ("P", "L", "S"):
            raise ValueError(f"Unsupported feature {f[0]} on layer {j}")
        if f[0] == "L":
            line(*map(float, f[1:5]), float(ss[f[5]][1:]) / 2000.0, not plane)
        if f[0] == "P":
            u, v = map(float, f[1:3])
            s = ss[f[3]]
            shape, w, h = dims(s, f[6])
            pads[round(u, 3), round(v, 3)] = (w, h)
            if shape in ["r", "thr"]:
                line(u, v, u, v, w / 2, not plane)
                if shape == "thr":
                    inner, ang, count, spoke = map(float, s.split("x")[1:])
                    inner /= 2000
                    for k in range(int(count)):
                        t = math.radians(ang + k * 360 / count)
                        line(
                            u,
                            v,
                            u + math.cos(t) * w / 2,
                            v + math.sin(t) * w / 2,
                            spoke / 2000,
                            True,
                        )
                    line(u, v, u, v, inner, True)
            elif shape == "oval":
                m = max(0, w - h) / 2
                b = max(0, h - w) / 2
                line(u - m, v - b, u + m, v + b, min(w, h) / 2, not plane)
            else:
                assert shape in ["rect", "s"], s
                xx, yy, q = sub(u, v, u, v, max(w, h) / 2)
                q[(abs(xx - u) <= w / 2) & (abs(yy - v) <= h / 2)] = not plane
        if f[0] == "S":
            assert not plane and "OC " not in l and f[1] == "P"
            for seg in l.split("OB ")[1:]:
                vs = nodes("OB " + seg)
                xx, yy, q = sub(*vs.min(0), *vs.max(0), 0.01)
                pts = (
                    np.array(np.meshgrid(xx.ravel(), yy.ravel(), indexing="ij"))
                    .reshape(2, -1)
                    .T
                )
                q[MplPath(vs).contains_points(pts).reshape(q.shape)] = (
                    " H" not in seg.splitlines()[0]
                )
    return x, y, a, pads


@functools.lru_cache(maxsize=4)
def neg(j, dp):
    x, y, a, _ = render(j, FS(j), dp, True)
    lab, _count = ndi.label(a)
    return x, y, lab


def plane_layer(n):
    # In this export isolated holes have antipads. Candidate layers lack some of them.
    v = len(drills(n))
    return [j for j in PWR if len(F[n][j]) < v and v]


def contacts(n, j):
    holes = drills(n)
    if not len(holes):
        return []
    if j in PWR:
        anti = {
            (round(float(p.split()[1]), 3), round(float(p.split()[2]), 3))
            for p in get(n, j)
            if p[0] == "P" and not SY(j)[p.split()[3]].startswith("thr")
        }
        return [
            k
            for k, (u, v, s) in enumerate(holes)
            if (round(u, 3), round(v, 3)) not in anti
        ]
    return list(range(len(holes)))


def plane_grid(n, j, dp):
    x, y, labels = neg(j, dp)
    inds = contacts(n, j)
    pts = drills(n)[inds, :2]
    seeds = labels[
        np.rint((pts[:, 0] - xt) / dp).astype(int),
        np.rint((pts[:, 1] - yt) / dp).astype(int),
    ]
    if np.any(seeds == 0):
        print("plane boundary", n, pts[seeds == 0])
    vals = Counter(seeds)
    if len(vals) > 1:
        print("seeds", n, vals)
    a = np.isin(labels, [k for k in vals if k])
    return x, y, a, {}


def prefixes(n):
    return sorted({r for r, *_ in refs[n] if not r.startswith(("C", "R", "TP", "D"))})


# Ordered supply paths. Loads default to equal shares per listed component.
jobs = {}


def add(n, source, load, current=None, kind="branch", weights=None):
    jobs[n] = (source.split(), load.split(), current, kind, weights)


def chain(parts, amps, kind):
    parts = parts.split()
    for a, b in itertools.pairwise(parts):
        common = ({t[0] for t in c[a].values()} & {t[0] for t in c[b].values()}) - {
            "GND",
            "$NONE$",
        }
        if a.startswith("U29"):
            common = {c[a]["2"][0]}
        if a.startswith("U17"):
            common = {c[a]["6"][0]}
        assert len(common) == 1, (a, b, common)
        add(common.pop(), a, b, amps, kind)


amps = [1.77191, 0.68731, 0.83822, 0.50817, 0.46796, 0.77396]
for h, cur in zip("ABCDEF", amps):
    chain(f"U29{h} L11{h} FB8{h} R239{h} R197{h}", cur, "buck " + h)
    n = c["R197" + h]["3"][0]
    load = [
        "U1 FB6",
        "U1 U33A L7 L9",
        "U1 L1 L2 L3 L4 L5 L6 FB1A FB1B FB1C FB1D FB2 U4 U5 U21 U22 U23 U24",
        "U33B",
        "U33C",
        "J6",
    ]["ABCDEF".index(h)]
    add(
        n,
        "R197" + h,
        load,
        cur,
        "rail",
        {"A": [0.85, 0.15], "B": [0.70, 0.26, 0.03, 0.01]}.get(h),
    )
for h, cur in zip("AB", [1.07, 0.56983]):
    chain(f"J8 F1{h} U17{h} R116{h} R123{h}", cur, "input " + h)
add("12VA", "R123A", "U29D U29E U29F R237", 1.07, "rail", [0.154, 0.081, 0.367, 0.398])
add("12VD", "R123B", "U29A U29B U29C U27", 0.56983, "rail", [0.29, 0.206, 0.467, 0.037])
chain("U27 R187", 0.02109, "aux")
add(
    "AUX_3.3V",
    "R187",
    "FB3 U26 U28 U7 U30A U30B U30C U30D U30E U30F U36",
    0.02109,
    "rail",
)
chain("R237 FB11 R238 U35", 0.426, "inverter in")
chain("U35 L13 L14 L15 L16 FB10 R251", None, "inverter out")
add("N5.3VA", "R251", "J6 U31", None, "rail")
add("N3.3VA", "U31", "U8A U8B U8C U8D", None, "rail")
add("N3V", "U38", "U36")
add("P1.2V_MGT", "U33A", "U1", None, "rail")
add("P3.3VA", "U33B", " ".join(prefixes("P3.3VA")).replace("U33B", ""), None, "rail")
add("P3.3VAD", "FB5", " ".join(prefixes("P3.3VAD")).replace("FB5", ""), None, "rail")
add("P1.8VA", "U33C", "U9 FB7", None, "rail")
for u, l in [("FB6", "U1"), ("FB7", "U9"), ("L9", "U1"), ("L7", "U1"), ("L8", "U1")]:
    n = next(
        v[0]
        for v in c[u].values()
        if v[0] in ("P1.8VAD", "P1.0V_MGT", "P1.8V_MGT", "VCCADC", "GNDADC")
    )
    add(n, u, l)
for n in (
    ["FANOUT_PWR", "VDD_250", "VDD_156", "LVDS_BUF_PWR"]
    + ["XBAR_PWR" + h for h in "ABCD"]
    + ["SFP_" + a + "_" + b + "_POWER" for a in "01" for b in ("RX", "TX")]
):
    p = prefixes(n)
    src = next(r for r in p if r.startswith(("L", "FB")))
    add(n, src, " ".join(r for r in p if r != src))
for n in ["EXT_P3.5VD", "EXT_P3.5VA", "EXT_P5.3VA", "EXT_N5.3VA", "OLD_12VA"]:
    add(
        n,
        "R261" if n.startswith("OLD") else "P2",
        "J6"
        if n.startswith("OLD")
        else " ".join(r for r in rlist(n).split() if r.startswith("R")),
        None,
        "alternate",
    )
for h in "ABCD":
    n = "VREF" + h
    add(
        n,
        "U14" + h,
        " ".join(r for r in rlist(n).split() if r.startswith("R66")),
        None,
        "reference",
    )
add("VOCM", "IC1", "U8A U8B U8C U8D", None, "reference")
add("VREF", "U9", "R144", None, "reference")


def patch(idx, x, y, dx, u, v, bx, by):
    """Select copper cells within a nominal electrode or plated hole."""
    i = round((u - x[0]) / dx)
    k = round((v - y[0]) / dx)
    if i < 0 or i >= len(x) or k < 0 or k >= len(y):
        return np.array([], np.int32)
    px = np.arange(max(i - int(bx / dx) - 1, 0), min(i + int(bx / dx) + 2, len(x)))
    py = np.arange(max(k - int(by / dx) - 1, 0), min(k + int(by / dx) + 2, len(y)))
    sub = idx[np.ix_(px, py)]
    val = sub[
        (((x[px, None] - u) / bx) ** 2 + ((y[None, py] - v) / by) ** 2 <= 1)
        & (sub >= 0)
    ]
    if not len(val) and idx[i, k] >= 0:
        val = np.array([idx[i, k]])
    return val


def solve(n, d=0.05, dp=0.2, folder="base", contact=0.54):
    """Solve one net for the recorded current split and for each isolated load."""
    src, loads, cur, kind, weights = jobs[n]
    via = drills(n)
    vlist = defaultdict(list)
    terms = defaultdict(list)
    planes = plane_layer(n)
    maps = {}
    I = []
    J = []
    G = []
    count = 0
    # Mid-layer depths using design stackup, via wall at fab minimum.
    depth = [0, 0]

    def thick(m):
        return 0.035 if m in PWR + [1, 18] else 0.0175

    for q in range(1, 18):
        depth.append(
            depth[-1]
            + (0.0762 if q in [1, 17] else 0.1016)
            + (thick(q) + thick(q + 1)) / 2
        )

    def connect(i, j, g):
        I.append(i)
        J.append(j)
        G.append(np.full(len(i), g))

    for j in [1, 18, 3, 5, 7, 9, 11, 13, 15] + planes:
        if j not in planes and not get(n, j):
            continue
        if j in planes:
            x, y, a, pad = plane_grid(n, j, dp)
            dx = dp
        else:
            x, y, a, pad = render(j, get(n, j), d, False)
            dx = d
        ix, iy = np.nonzero(a)
        idx = np.full(a.shape, -1, np.int32)
        idx[ix, iy] = np.arange(count, count + len(ix), dtype=np.int32)
        count += len(ix)
        maps[j] = (x, y, ix.astype(np.int32), iy.astype(np.int32), idx[ix, iy])
        r = 0.50 if j in PWR + [1, 18] else 1.0
        for u, v in ((idx[1:], idx[:-1]), (idx[:, 1:], idx[:, :-1])):
            ok = (u >= 0) & (v >= 0)
            connect(u[ok], v[ok], 1 / r)

        for ref, k, side, u, v in refs[n]:
            if side != j or ref not in src + loads:
                continue
            w, h = pad.get((round(u, 3), round(v, 3)), (0.18, 0.18))
            p = patch(idx, x, y, dx, u, v, w * contact / 2, h * contact / 2)
            assert len(p), (ref, k, j, u, v, "pad absent")
            terms[ref].append(p)
        for a1 in contacts(n, j):
            u, v, s = via[a1]
            pkey = (round(u, 3), round(v, 3))
            if j not in planes and pkey not in pad:
                continue
            diameter = float(syms(drilltext)[str(int(s))][1:]) / 1000
            p = patch(idx, x, y, dx, u, v, diameter / 2, diameter / 2)
            if len(p):
                vlist[a1].append((depth[j], p, diameter))
        del idx, ok, a, u, v
    # Treat each component's same-net contacts as ideal electrodes.
    joins = []
    electrodes = {}
    for ref in src + loads:
        assert len(terms[ref]), (n, ref)
        p = np.concatenate(terms[ref])
        joins.append(p)
        electrodes[ref] = p[0]
    vs = []
    vr = []
    vg = []
    for items in vlist.values():
        seq = sorted(items, key=lambda k: k[0])
        joins.extend(p for z, p, dia in seq)
        for (z1, p1, t), (z2, p2, _) in itertools.pairwise(seq):
            g = math.pi * (t + 0.0254) * 0.0254 / (0.0175 * (z2 - z1))
            vs.append(p1[0])
            vr.append(p2[0])
            vg.append(g)
    if vs:
        I.append(np.array(vs))
        J.append(np.array(vr))
        G.append(np.array(vg))
    # Merge touching contact patches transitively.
    ren = np.arange(count, dtype=np.int32)
    for p in joins:
        if len(p) > 1:
            zc = np.unique(ren[p])
            external = np.setdiff1d(zc, p)
            if len(external):
                for z1 in external:
                    ren[ren == z1] = zc[0]
            ren[p] = zc[0]
    rr = ren[np.concatenate(I)]
    cc = ren[np.concatenate(J)]
    W = sp.csr_matrix((np.concatenate(G), (rr, cc)), shape=(count, count))
    I.clear()
    J.clear()
    G.clear()
    del rr, cc
    W = W + W.T
    ele = {k: ren[i] for k, i in electrodes.items()}
    _, lab = sp.csgraph.connected_components(W, directed=False)
    active = lab == lab[ele[src[0]]]
    assert all(active[i] for i in ele.values()), (
        "disconnected",
        n,
        [k for k, i in ele.items() if not active[i]],
    )
    root = ele[src[0]]
    active[root] = False
    L = sp.diags(np.asarray(W.sum(1)).ravel(), format="csr") - W
    del W
    # Carry one ampere from source contact to load(s), using one RHS per load.
    # The reciprocal terminal matrix gives each single-end and mixed case.
    rev = np.cumsum(active) - 1
    row = np.array([rev[ele[k]] for k in loads])
    assert all(ele[k] != root for k in loads)
    lu = spl.splu(L[active, :][:, active].tocsc())
    del L
    w = np.array(weights if weights else [1 / len(loads)] * len(loads))
    vec = np.zeros(active.sum())
    np.add.at(vec, row, w)
    v = lu.solve(vec)
    vv = np.full(count, np.nan)
    vv[active] = v
    vv[root] = 0
    vv = vv[ren]
    bulk = v[row]
    eq = bulk @ w
    single = []
    for i in row:
        if len(row) == 1:
            single.append(eq)
            continue
        vec[:] = 0
        vec[i] = 1
        single.append(lu.solve(vec)[i])
    del lu
    file = Path(folder) / (n + ".npz")
    file.parent.mkdir(exist_ok=True)
    out = {}
    for j, (x, y, ix, iy, k) in maps.items():
        val = vv[k]
        ok = np.isfinite(val)
        if not ok.any():
            continue
        out["x" + str(j)] = x[ix[ok]].astype("f")
        out["y" + str(j)] = y[iy[ok]].astype("f")
        out["v" + str(j)] = val[ok].astype("f")
    np.savez(file, **out)
    return {
        "net": n,
        "group": kind,
        "source": src[0],
        "layer": "/".join(map(str, planes)) or "local",
        "vias": sum(len(contacts(n, j)) for j in planes),
        "mesh": d,
        "plane_mesh": dp,
        "load": loads,
        "weights": w.tolist(),
        "amp": cur,
        "Req": float(eq),
        "Rmix": bulk.tolist(),
        "Rsingle": single,
        "drop": eq * cur if cur else None,
    }


def batch(which, folder):
    for n in which:
        local = jobs[n][3] in ("branch", "alternate", "reference")
        big = n in ("P3.3VD", "AUX_3.3V", "P1.8VD", "P3.3VA")
        planes = plane_layer(n)
        d = 0.06 if planes else (0.035 if local else 0.032)
        dp = 0.245 if big else (0.085 if local else 0.16)
        if folder == "fine":
            d = 0.04 if planes else 0.022
            dp = 0.19 if big else (dp * 0.75)
        st = time.time()
        r = solve(n, d, dp, folder)
        (Path(folder) / (n + ".json")).write_text(json.dumps(r, indent=2))
        print(f"{n:<22} {r['Req']:7.3f} mOhm   {time.time() - st:.1f}s", flush=True)


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ("base", "fine"):
        raise SystemExit("Usage: python copper.py {base,fine} [NET ...]")
    batch(sys.argv[2:] or list(jobs), sys.argv[1])
