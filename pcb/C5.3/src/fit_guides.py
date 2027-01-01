"""Nominal 3D assembly guides. Run from pcb/C5.3 using CadQuery 2.8 and trimesh 5.
Wire curves start at the coil edge. The pad locations and strain relief are not known.
No wire, glass bond or connector manufacturing tolerances are included.
"""

import csv
import json
import math
from itertools import pairwise
from math import cos, pi, sin
from pathlib import Path

import cadquery as cq
import numpy as np
import trimesh
from scipy.interpolate import CubicSpline
from scipy.spatial.distance import cdist

mech = Path("../../mechanical")


def step(p):
    return cq.importers.importStep(str(mech / (p + ".step"))).val()


def box(x, y, z, w, d, h):
    return cq.Workplane("XY").box(w, d, h).translate((x, y, z)).val()


def flex():
    with open("Assembly/FPC-section.csv") as f:
        p = [
            (float(r["X"]), float(r["Z"]), math.radians(float(r["tangent deg"])))
            for r in csv.DictReader(f)
        ]
    pts = [(x - 0.1 * sin(t), z + 0.1 * cos(t)) for x, z, t in p] + [
        (x + 0.1 * sin(t), z - 0.1 * cos(t)) for x, z, t in p[::-1]
    ]
    b = (
        cq.Workplane("XZ", origin=(0, -126.60, 0))
        .polyline(pts)
        .close()
        .extrude(5.1)
        .val()
    )
    return b.fuse(box(12.20, -130.15, 16.05, 3.40, 7.15, 0.2)).clean()


def main():
    F = flex()
    print("FPC valid", F.isValid(), len(F.Solids()), F.Volume())
    P = box(-7.15, -106.82, 16.15, 4.6, 4.97, 1.0)
    A = box(0, -47.55, 19.885, 23.0, 27.3, 0.27)
    for k, s in [("FPC", F), ("H08 plug", P), ("Antenna", A)]:
        for name in (
            "CNC/Frame",
            "CNC/Base",
            "Parts/Frame-Nylon",
            "Parts/Pan_bracket",
            "Parts/Glass",
            "Parts/REF_DriverArea",
            "Parts/REF_AMOLED",
            "Parts/BoardScrew1",
            "Parts/Strip_1",
            "Parts/Strip_2",
            "PCB-C5.3/Main-PCB",
        ):
            o = step(name)
            if s.distance(o) < 1.8:
                print(
                    k, name, round(s.distance(o), 4), round(s.intersect(o).Volume(), 5)
                )
    for ref, d in json.loads(Path("Main/layout.json").read_text())["parts"].items():
        if ref.startswith(("TP", "NT")):
            continue
        x, y = d["x"] - 37.4, -104 - d["y"]
        o = box(x, y, 16.65 - d["z"] / 2, d["w"], d["h"], d["z"])
        if abs(x - 13) < 6 and abs(y + 130) < 8 and F.distance(o) < 0.55:
            print("FPC", ref, F.distance(o), F.intersect(o).Volume())
        if ref != "J9" and abs(x + 7) < 8 and abs(y + 107) < 8 and P.distance(o) < 0.8:
            print("plug", ref, P.distance(o), P.intersect(o).Volume())


def path(X=16.10, r=0.80, theta=0):
    x, z = 13.92, 19.09
    p = [(x, z, 0)]

    def arc(radius, angle):
        u, v, t = p[-1]
        for i in range(1, 41):
            a = t + angle * i / 40
            p.append(
                (u + radius * (sin(a) - sin(t)), v + radius * (cos(t) - cos(a)), a)
            )

    p.append((X - r, z, 0))
    arc(-r, -pi / 2)
    q = (X - 13.90 - r - 2 * r * sin(theta)) / cos(theta)
    d = 3.04 - 2 * r * cos(theta) + q * sin(theta)
    p.append((X, z - r - d, -pi / 2))
    arc(-r, -pi / 2 - theta)
    u, v, t = p[-1]
    p.append((u + q * cos(t), v + q * sin(t), t))
    arc(r, theta)
    return p, X - r - x + pi * r + 2 * r * theta + q + d


def fold():
    lo = 0
    hi = 0.95
    for _ in range(60):
        mid = (lo + hi) / 2
        if path(theta=mid)[1] < 0.98 + math.hypot(6.5, 1.04):
            lo = mid
        else:
            hi = mid
    p, L = path(theta=mid)
    print("flex", mid, L, p[-1], min(z for x, z, t in p))
    with open("Assembly/FPC-section.csv", "w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["arc mm", "X", "Z", "tangent deg"])
        for i, (x, z, t) in enumerate(p):
            w.writerow(
                [
                    round(
                        sum(math.dist(a[:2], b[:2]) for a, b in pairwise(p[: i + 1])),
                        5,
                    ),
                    round(x, 5),
                    round(z, 5),
                    round(t * 180 / pi, 4),
                ]
            )


def route(sign):
    # assumed start from antenna edge, no pad run included
    s = sign
    x = -10.5 + s * 0.36
    u = -7.1 + s * 0.50
    pts = [
        (x, -61.23, 19.88),
        (x, -62.2, 19.62),
        (x, -63.55, 19.19),
        (x, -65, 19.15),
        (x, -68, 19.15),
        (x, -76, 19.15),
        (x, -84, 19.15),
        (x, -92, 19.15),
        (x, -98.6, 19.15),
        (x, -99.95, 19.15),
        (x + 0.30, -101.02 + 0.24 * s, 19.15),
        (-9.0 + 0.25 * s, -102.02 + 0.31 * s, 19.15),
        (u - 1.02, -102.78 + 0.19 * s, 19.19),
        (u - 0.35, -103.22 + 0.05 * s, 18.98),
        (u - 0.075, -103.36, 18.60),
        (u, -103.4, 18.18),
        (u, -103.4, 17.75),
        (u, -103.4, 16.98),
    ]
    # Turn into the rear-facing DF58. Lead exit is at Z=16.12.
    for a in np.linspace(0, math.pi / 2, 17)[1:]:
        pts.append(
            (
                u + (-0.05 + 0.10 * s) * math.sin(a) ** 2,
                -103.4 - 0.86 * (1 - math.cos(a)),
                16.98 - 0.86 * math.sin(a),
            )
        )
    pts.append((-7.15 + 0.6 * s, -104.335, 16.12))
    pts = np.array(pts)
    ds = np.cumsum([0, *np.linalg.norm(np.diff(pts, axis=0), axis=1)])
    spl = CubicSpline(ds, pts)
    t = np.linspace(0, ds[-1], 900)
    v = spl(t, 1)
    a = spl(t, 2)
    radius = (np.linalg.norm(v, axis=1) ** 3) / np.linalg.norm(np.cross(v, a), axis=1)
    path = spl(t)
    print(
        "Rmin",
        radius.min(),
        path[radius.argmin()],
        "L",
        np.linalg.norm(np.diff(path, axis=0), axis=1).sum(),
    )
    return path


def distance(shape, path):
    v, t = shape.tessellate(0.005, 0.07)
    mesh = trimesh.Trimesh([vtx.toTuple() for vtx in v], t)
    return np.concatenate(
        [-trimesh.proximity.signed_distance(mesh, a) for a in np.array_split(path, 75)]
    )


def wires():
    a, b = route(1), route(-1)
    r = 0.28
    m = cdist(a, b)
    assert m.min() > 2 * r
    print("wire clearance", m.min() - r * 2, a[np.argmin(m) // len(b)])
    for f in [
        "Parts/Frame-Nylon",
        "Parts/Pan_bracket",
        "PCB-C5.3/Main-PCB",
        "CNC/Base",
    ]:
        s = step(f)
        pts = np.vstack([a, b])
        d = distance(s, pts) - r
        print(f, d.min(), pts[d.argmin()])
        assert d.min() > 0
    with open("Assembly/NFC-guides.csv", "w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["name", "index", "X", "Y", "Z", "radius mm"])
        for name, line in [("H08.1", b), ("H08.2", a)]:
            for i, row in enumerate(line):
                w.writerow([name, i, *np.round(row, 5), r])


if __name__ == "__main__":
    fold()
    wires()
    main()
