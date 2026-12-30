"""Local electrostatic finite volume model for J2 to the first ADS1232.
Cell centres, harmonic face conductance, geometrically exact rectangular terminal
breakpoints. Copper geometry from KiCad. No mechanical bodies or connector pins.
Reference is the rest of the copper. All four filled layers and via walls are included.
Units of axes mm, matrix entries fF. Run with OPENBLAS_NUM_THREADS=1.
"""

import json
import sys
import time
from pathlib import Path

import numpy as np
import pyamg
import scipy.sparse as sp
import scipy.sparse.linalg as la
import shapely as sh

np.random.seed(72)
start = time.time()

nets = ["other", "USB_DP", "USB_DM", "INP1", "INN1", "P1", "N1", "AV3"]


def cat(n):
    return nets.index(n) if n in nets else 0


def axis(a, m):
    return np.concatenate(
        [
            np.linspace(s[0], t[0], round(t[1] * m), endpoint=False)
            for s, t in zip(a, a[1:])
        ]
        + [[a[-1][0]]]
    )


def solve(m=1, mask=3.5, tag="base", pull=0):
    # pull optionally retreats the B.Cu connector pad row. A what-if only, not a footprint change.
    wide = tag.endswith("-wide")
    x = axis(
        [
            *([(2.6, 0), (5.8, 22)] if wide else [(5.8, 0)]),
            (6.7, 6),
            (7.2, 7),
            (8.9, 20),
            (9.45, 6),
            (9.89, 7),
            (10.43, 12),
            (10.45, 1),
            (10.87, 9),
            (11.05, 5),
            (11.41, 9),
            (11.45, 1),
            (11.89, 10),
            (12.05, 4),
            (12.43, 8),
            (12.87, 7),
            (13.41, 5),
            (14.8, 7),
            *([(19, 19)] if wide else []),
        ],
        m,
    )
    y = axis(
        [
            *([(0.5, 0), (3, 15)] if wide else [(3, 0)]),
            (4.325, 6),
            (5, 6),
            (5.4 - pull, 5),
            (5.875 - pull, 12),
            (5.99, round(4 + pull * 24)),
            (6.57, 13),
            (6.88, 7),
            (7.4, 5),
            (8.6, 13),
            (9.2, 6),
            (10.2, 5),
            *([(13.5, 17)] if wide else []),
        ],
        m,
    )
    z = axis(
        [
            *([(-3.0, 0), (-1.50, 4)] if wide else [(-1.50, 0)]),
            (-0.55, 4),
            (-0.2, 4),
            (-0.09, 3),
            (-0.05, 2),
            (-0.035, 1),
            (0, 2),
            (0.08, 4),
            (0.098, 1),
            (0.185, 3),
            (0.35, 3),
            (0.75, 3),
            (1.12, 3),
            (1.432, 4),
            (1.450, 1),
            (1.53, 4),
            (1.565, 2),
            (1.58, 1),
            (1.62, 2),
            (1.73, 3),
            (2.08, 4),
            (3.03, 4),
            *([(4.53, 4)] if wide else []),
        ],
        min(m, 1.35),
    )

    def mids(a):
        return (a[1:] + a[:-1]) / 2

    Z, Y, X = map(mids, [z, y, x])
    xx, yy = np.meshgrid(X, Y)
    roi = sh.box(x[0], y[0], x[-1], y[-1])
    face = np.full((len(Z), len(Y), len(X)), -1, dtype=np.int8)
    epsilon = np.where(Z[:, None, None] < 0, 1.0, 4.15) * np.ones_like(face)
    epsilon[Z >= 1.53] = 1.0
    epsilon[(Z >= 1.53) & (Z < 1.58)] = mask
    epsilon[(Z >= -0.05) & (Z < 0)] = mask

    def fill(obj, n, z0, z1, opening=False):
        if not obj.intersects(roi):
            return
        sh.prepare(obj)
        q = sh.intersects_xy(obj, xx, yy)
        if opening:
            for i in np.flatnonzero(Z < 0 if z0 < 0 else Z >= 1.53):
                epsilon[i][q] = 1.0
        for i in np.flatnonzero((Z >= z0) & (Z < z1)):
            a = face[i][q]
            assert np.all((a < 0) | (a == cat(n))), (i, n, np.unique(a))
            face[i][q] = cat(n)

    for l, (z0, z1) in [
        (3, (-0.035, 0)),
        (2, (0.08, 0.098)),
        (1, (1.432, 1.450)),
        (0, (1.53, 1.565)),
    ]:
        for n, j, g in d["zones"]:
            if j == l:
                fill(sh.from_wkb(g), n, z0, z1)
        for n, j, p, q, w in d["tracks"]:
            if j == l:
                fill(sh.LineString([p, q]).buffer(w / 2), n, z0, z1)
        for n, j, p, k, g, drill in d["pads"]:
            if j != l:
                continue
            obj = sh.from_wkb(g)
            if pull and l == 3 and k.startswith("J2."):
                obj = obj.intersection(sh.box(7, 2, 15, 5.875 - pull))
            fill(obj, n, z0, z1, l in (3, 0))
    for n, p, w, r in d["vias"]:
        # solid barrel approximates plated wall. same outer annulus as native board.
        fill(sh.Point(p).buffer(w / 2), n, -0.035, 0)
        fill(sh.Point(p).buffer(w / 2), n, 0.08, 0.098)
        fill(sh.Point(p).buffer(w / 2), n, 1.432, 1.45)
        fill(sh.Point(p).buffer(w / 2), n, 1.53, 1.565)
        fill(sh.Point(p).buffer((r + 0.04) / 2), n, 0, 1.53)
    # Zero normal flux on the outside boundary.
    shape = face.shape
    cells = face.size
    print(tag, "model", shape, "cells", cells, flush=True)
    idx = np.arange(cells, dtype=np.int32).reshape(shape)
    dx = np.diff(x)[None, None, :]
    dy = np.diff(y)[None, :, None]
    dz = np.diff(z)[:, None, None]
    H = sp.csr_matrix((cells, cells))
    for k, spacing, S in [(0, dz, dx * dy), (1, dy, dx * dz), (2, dx, dy * dz)]:
        left = [slice(None)] * 3
        right = left.copy()
        left[k] = slice(None, -1)
        right[k] = slice(1, None)
        a, b = tuple(left), tuple(right)
        metric = spacing / epsilon
        G = 8.854187818 * S * 2 / (metric[a] + metric[b])
        H += sp.coo_matrix(
            (-G.ravel(), (idx[a].ravel(), idx[b].ravel())), (cells, cells)
        ).tocsr()
    H = H + H.T
    diag = -np.asarray(H.sum(axis=1)).ravel()
    H = H + sp.diags(diag, format="csr")
    free = face.ravel() < 0
    v = face.ravel()[~free]
    # Project the fine mesh fixed-node coordinates to conductors.
    cmap = sp.csr_matrix(
        (np.ones(len(v)), (np.arange(len(v)), v)), shape=(len(v), len(nets))
    )
    blocks = H[~free, :]
    bus = cmap.T @ blocks
    B = bus[:, free]
    D = (bus[:, ~free] @ cmap).toarray()
    A = H[free, :][:, free]
    del blocks, bus, H
    ml = pyamg.smoothed_aggregation_solver(A, max_coarse=400)
    M = ml.aspreconditioner()
    res = {
        "mesh": m,
        "surface_mask_er": mask,
        "pad_retreat_mm": pull,
        "cells": cells,
        "free_dof": int(free.sum()),
        "coupling_fF": {},
        "residual": {},
    }
    for j in [1, 2]:
        b = -B[j, :].toarray().ravel()
        u, info = la.cg(A, b, M=M, rtol=1e-10, atol=0, maxiter=350)
        assert not info
        rel = np.linalg.norm(A @ u - b) / np.linalg.norm(b)
        c = D[:, j] + B @ u
        assert np.all(np.delete(c, j) < 1.0e-5)
        res["coupling_fF"][nets[j]] = {
            k: float(-v) for k, v in zip(nets, c) if k != nets[j]
        }
        res["residual"][nets[j]] = float(rel)
        print(
            tag,
            nets[j],
            np.round(-c, 4),
            round(time.time() - start, 2),
            "s",
            flush=True,
        )
    a, b = res["coupling_fF"].values()
    assert abs(a["USB_DM"] - b["USB_DP"]) < 1e-5
    for n in ["INP1", "INN1", "P1", "N1"]:
        res[n + "_fF"] = a[n] - b[n]
    res["input_diff_fF"] = res["INP1_fF"] - res["INN1_fF"]
    res["source_diff_fF"] = res["P1_fF"] - res["N1_fF"]
    Path("raw/field3d-" + tag + ".json").write_text(json.dumps(res, indent=2))


for tag in sys.argv[1:]:
    stage, mesh = tag.split("-")
    d = json.loads(
        Path("raw/Base.json" if stage == "before" else "raw/Main.json").read_text()
    )
    solve(
        tag=tag,
        m={"lo": 0.8, "nom": 1.0, "hi": 1.30, "air": 1.0, "wide": 1.0}[mesh],
        mask=1 if mesh == "air" else 3.5,
    )
