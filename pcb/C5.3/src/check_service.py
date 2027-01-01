"""C5.5 assembly mesh checks in mm. Does not estimate contact forces."""

import fcl
import numpy as np
import trimesh as tr

g = tr.load("../../mechanical/PCB-C5.3/Assembly.glb", process=False).geometry
for m in g.values():
    m.vertices = m.vertices[:, [0, 2, 1]] * [1000, -1000, 1000]


def obj(m):
    a = fcl.BVHModel()
    a.beginModel(len(m.faces), len(m.vertices))
    a.addSubModel(
        np.array(m.vertices, dtype="float64"), np.array(m.faces, dtype="int32")
    )
    a.endModel()
    return fcl.CollisionObject(a)


O = {k: obj(m) for k, m in g.items()}


def gap(a, b):
    return fcl.distance(a, b, fcl.DistanceRequest(), fcl.DistanceResult())


for k in ["H01." + str(j) for j in range(1, 7)] + [
    "H08_plug",
    "M_plug",
    "R_plug",
    "RingScrew0",
    "RingScrew1",
    "H08.1",
    "H08.2",
]:
    print(
        k,
        sorted((round(gap(O[k], o), 4), n) for n, o in O.items() if n != k)[:6],
        flush=True,
    )
for x in (-50.2, 50.2):
    tool = obj(
        tr.creation.cylinder(radius=1.9, height=18, sections=80).apply_translation(
            [x, -96, 1.7]
        )
    )
    print(
        "Head insertion before wiring",
        x,
        sorted(
            (round(gap(tool, o), 4), n)
            for n, o in O.items()
            if not n.startswith(("RingScrew", "H0", "Plate", "Feet"))
        )[:5],
    )
# Same neutral-axis length as FPC-section.csv. Hold first turn fixed.
rows = np.loadtxt("Assembly/FPC-section.csv", delimiter=",", skiprows=1)


def flex(fraction):
    q = rows.copy()
    angles = np.radians(q[:, 3])
    angles[42:] += (-np.pi / 2 - angles[42:]) * min(fraction, 1)

    ds = np.diff(q[:, 0])
    for i in range(42, len(q)):
        a = (angles[i] + angles[i - 1]) / 2
        q[i, 1:3] = q[i - 1, 1:3] + ds[i - 1] * np.array([np.cos(a), np.sin(a)])
    # With the tail vertical, move the top bend 0.40 mm into the middle of the slot.
    shift = max(0, fraction - 1) * 2
    q[1:, 1] -= shift
    q[42:, 2] -= shift

    def strip(xz, aa, lo, hi, y, w):
        out = []
        for dy, d in [(-w / 2, lo), (w / 2, lo), (w / 2, hi), (-w / 2, hi)]:
            out.append(
                np.stack(
                    [
                        xz[:, 0] + d * np.sin(aa),
                        np.full(len(aa), y + dy),
                        xz[:, 1] - d * np.cos(aa),
                    ],
                    axis=1,
                )
            )
        pts = np.stack(out, axis=1).reshape((-1, 3))
        faces = [[0, 1, 2], [0, 2, 3], [-4, -3, -2], [-4, -2, -1]]
        for j in range(0, len(pts) - 4, 4):
            for r in range(4):
                u = j + r
                v = j + (r + 1) % 4
                faces.extend([[u, v, u + 4], [u + 4, v, v + 4]])
        return tr.Trimesh(pts, np.array(faces) % len(pts), process=False)

    a = angles[-1]

    def at(d):
        return q[-1, 1:3] + d * np.array([np.cos(a), np.sin(a)])

    return tr.util.concatenate(
        [
            strip(q[:, 1:3], angles, -0.1, 0.1, -129.15, 5.1),
            strip(np.array([at(0), at(3.4)]), [a, a], -0.1, 0.1, -130.15, 7.15),
            strip(np.array([at(0.8), at(2.8)]), [a, a], 0.1, 0.3, -130.15, 6.8),
        ]
    )


obstacles = [
    "Ring",
    "Deck",
    "M_pcb",
    "M_J1",
    "M_U1",
    "M_C55",
    "M_C56",
    "M_C78",
    "M_R141",
]
D = []
for t in np.linspace(0, 1.2, 241):
    a = obj(flex(t))
    D.append([gap(a, O[k]) for k in obstacles])
for k, d in zip(obstacles, np.array(D).T):
    print(
        "Unfold 201 + center 40 poses",
        k,
        "min",
        round(min(d), 5),
        "at",
        np.argmin(d) / 200,
        "after first sample",
        round(min(d[1:]), 6),
    )

assert np.min(np.array(D)[1:]) > 0
assert min(np.array(D)[:, 0]) > 0.90
for k in ("H08_plug", "M_plug", "R_plug"):
    for n in ("Deck", "Ring", "BoardScrew0", "BoardScrew1", "M_Q1", "M_R6"):
        assert gap(O[k], O[n]) > 0.1, (k, n)
for k in ("RingScrew0", "RingScrew1"):
    for n in ("H03", "H04", "E_cell", "M_pcb"):
        assert gap(O[k], O[n]) > 0.7, (k, n)
for j in range(1, 7):
    for n in ("Deck", "Ring", "R_pcb", "M_pcb", "H03", "H04", "E_cell", "Plate"):
        assert gap(O["H01." + str(j)], O[n]) > 0.25, (j, n)
