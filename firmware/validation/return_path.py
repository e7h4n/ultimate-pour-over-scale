"""Resistive approximation of the actual A5 ground at DC, no amplifier/thermal/RF terms."""

import csv
import json
import sys
from pathlib import Path

import numpy as np
import pyamg
import scipy.sparse as sp
import shapely as sh

out = Path(sys.argv[1])
pitch = float(sys.argv[2]) / 1000
d = json.loads((out / "ground.json").read_text())
geo = [[] for _ in range(4)]
for i, line in d["zones"]:
    geo[i].append(sh.Polygon(line).buffer(0))
for i, a, b, w in d["lines"]:
    geo[i].append(sh.LineString([a, b]).buffer(w / 2))
pins = {}
for name, layers, (x, y), w, h, drill in d["pads"]:
    for i in layers:
        geo[i].append(sh.box(x - w / 2, y - h / 2, x + w / 2, y + h / 2))
    pins[name] = (layers[-1], x, y)
    if drill:
        d["vias"].append([x, y, min(w, h), drill])
for x, y, w, _ in d["vias"]:
    disk = sh.Point(x, y).buffer(w / 2)
    for g in geo:
        g.append(disk)
xgrid = np.arange(0, 87, pitch)
ygrid = np.arange(0, 32.5, pitch)
m = []
for shapes in geo:
    u = sh.union_all(shapes)
    sh.prepare(u)
    m.append(sh.contains_xy(u, xgrid[None, :], ygrid[:, None]))
m = np.array(m)
ids = np.full(m.shape, -1, np.int32)
ids[m] = np.arange(m.sum(), dtype=np.int32)
N = int(m.sum())


def at(i, x, y):
    idx = ids[i, round(y / pitch), round(x / pitch)]
    assert idx >= 0, (i, x, y)
    return int(idx)


# Conductances expressed as inverse milliohms. Idealized solid pad centers
# with a lumped copper via barrel, 20 um assumed plating.
rho = 1.724e-8
a = []
b = []
val = []
for i, cu in enumerate([35, 18, 18, 35]):
    I = ids[i]
    for u, v in [(I[1:], I[:-1]), (I[:, 1:], I[:, :-1])]:
        ok = (u >= 0) & (v >= 0)
        a.append(u[ok])
        b.append(v[ok])
        val.append(np.full(int(ok.sum()), cu * 1e-9 / rho))
for i, depth in enumerate([0.1065, 1.352, 0.1065]):
    a.append([at(i, x, y) for x, y, w, drill in d["vias"]])
    b.append([at(i + 1, x, y) for x, y, w, drill in d["vias"]])
    val.append([np.pi * drill * 20e-9 / (rho * depth) for x, y, w, drill in d["vias"]])
A = sp.csr_matrix(
    (np.concatenate(val), (np.concatenate(a), np.concatenate(b))), shape=(N, N)
)
del a, b, val
A = A + A.T
n, group = sp.csgraph.connected_components(A, directed=False)
ref = at(*pins["J2.1"])
use = group == group[ref]
A = A[use][:, use]
L = sp.csgraph.laplacian(A).tocsr()
del A
port = {}
for pin in (
    "J2.1",
    "J2.3",
    "J3.3",
    "U9.2",
    "R122.2",
    "R125.2",
    "R132.2",
    "R135.2",
    "NT1.1",
    "NT3.1",
):
    node = at(*pins[pin])
    assert use[node], pin
    port[pin] = int(use[:node].sum())
print("pitch", pitch, "copper nodes", N, "connected", L.shape[0], flush=True)
# Anchor J2.1 mathematically via unit conductance; balanced sources force
# zero net anchor current. Reject solves with large residuals.
L[port["J2.1"], port["J2.1"]] += 1.0
ml = pyamg.ruge_stuben_solver(L)
rows = []
for source, share in [("J3.3", 0.5), ("J3.3", 1.0), ("J3.3", 0.0), ("U9.2", 0.5)]:
    cur = np.zeros(L.shape[0])
    cur[port[source]] = 0.5
    cur[port["J2.1"]] -= 0.5 * share
    cur[port["J2.3"]] -= 0.5 * (1 - share)
    v = ml.solve(cur, tol=1e-8, maxiter=100, accel="cg")
    err = np.linalg.norm(L @ v - cur)
    assert err < 1e-7, err
    for name, neg, ref in [
        ("1A", "R122.2", "NT1.1"),
        ("1B", "R125.2", "NT1.1"),
        ("2A", "R132.2", "NT3.1"),
        ("2B", "R135.2", "NT3.1"),
    ]:
        uv = (v[port[neg]] - v[port[ref]]) * 1000
        rows.append(
            [
                pitch,
                L.shape[0],
                source,
                share,
                name,
                uv,
                -uv / 3300,
                -3 * uv / 3300,
                err,
            ]
        )
    print(source, share, "max abs uV", max(abs(r[5]) for r in rows[-4:]), flush=True)
with (out / f"ground-{sys.argv[2]}.csv").open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(
        [
            "pitch_mm",
            "connected_nodes",
            "source_to_J2",
            "share_to_1",
            "variant",
            "delta_EXminus_REFminus_uV",
            "error_1kg_g",
            "error_3kg_g",
            "residual_A",
        ]
    )
    w.writerows(rows)
