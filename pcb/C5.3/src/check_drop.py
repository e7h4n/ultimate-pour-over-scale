"""C5.8 assembly mesh checks in mm. Does not estimate contact forces."""

import io
import subprocess
from itertools import pairwise

import fcl
import numpy as np
import trimesh as tr

g = tr.load("../../mechanical/PCB-C5.3/Assembly.glb", process=False).geometry
old = tr.load(
    io.BytesIO(
        subprocess.check_output(
            ["git", "show", "3b39bfb:mechanical/PCB-C5.3/Assembly.glb"]
        )
    ),
    file_type="glb",
    process=False,
).geometry
for key in ["G_cover", "Plate", "AMOLED"]:
    assert np.array_equal(old[key].vertices, g[key].vertices)
    assert np.array_equal(old[key].faces, g[key].faces)
    print(key, "matches 3b39bfb vertices and faces")
screws = ["RingScrew" + str(i) for i in (0, 1, 5, 6, 7, 8)]
assert {k for k in g if k.startswith("RingScrew")} == set(screws)
assert not any(k.startswith("FrontBond") for k in g)
assert {"Bar0", "Bar1", "Glue1b", *(f"Glue{i}" for i in range(7))} <= g.keys()
print("Two front and four rear screws, bars and glass bonds present.")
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


def group(keys):
    return obj(tr.util.concatenate([g[k] for k in keys]))


board = [k for k in g if k.startswith("M_") and k != "M_plug"]
rear = ["R_pcb", "R_SW1", "R_J1", "R_J2", "R_R1", "R_R2", "R_U1", "R_C1", "Btn"]
print("Bench: 121 poses per approach. Fold: 241 poses. Drop: 241 poses, +24 to 0 mm.")


def sweep(label, moving, fixed, z_values, y_values=None):
    a = group(moving)
    d = []
    if y_values is None:
        y_values = np.zeros_like(z_values)
    for dy, dz in zip(y_values, z_values, strict=True):
        a.setTranslation(np.array([0, dy, dz], float))
        d.append([gap(a, b) for b in fixed.values()])
    for k, values in zip(fixed, np.array(d).T):
        print(
            label,
            k,
            round(min(values), 6),
            "at Y/Z",
            round(float(y_values[np.argmin(values)]), 4),
            round(float(z_values[np.argmin(values)]), 4),
            "before seating",
            round(min(values[:-1]), 6),
            flush=True,
        )
    assert np.min(d[:-1]) > 0, label
    return np.array(d)


bench = sweep(
    "bench",
    board,
    {
        "tail": obj(flex(1.2)),
        "deck": O["Deck"],
        "display": group(["AMOLED", "DriverArea"]),
    },
    np.linspace(-24, 0, 121),
)
assert bench[:, 0].min() > 0.39
g["Upright"] = flex(1.2)
sweep(
    "panel + tail",
    ["AMOLED", "DriverArea", "Upright"],
    {"deck": O["Deck"]},
    np.linspace(24, 0, 121),
)
D = []
obs = {
    "deck": O["Deck"],
    "J1": O["M_J1"],
    "screen": group(["DriverArea", "AMOLED"]),
    "pcba": group([k for k in board if k != "M_J1"]),
}
for t in np.linspace(1.2, 0, 241):
    a = obj(flex(t))
    D.append([gap(a, b) for b in obs.values()])
print("bend", list(obs), np.min(D, axis=0), np.min(D[:-1], axis=0), flush=True)
assert np.min(D[:-1]) > 0 and np.min(np.array(D)[:, 3]) > 0.19
upper = {
    "board": board + ["BoardScrew0", "BoardScrew1"],
    "deck": ["Deck"],
    "FPC": ["C54_FPC", "Panel_BTB"],
    "panel": ["AMOLED", "DriverArea", "DisplayBond"],
    "glass": ["G_cover"],
    "other": ["H06_plug", "Bar0", "Bar1", "H06.1", "H06.2"]
    + [k for k in g if k.startswith(("Spk", "H08", "T_", "Glue", "Wire", "ANT_"))],
}
for label, moving in upper.items():
    d = sweep(label, moving, {"ring": O["Ring"]}, np.linspace(24, 0, 241))
    if label in ("board", "FPC", "panel", "other"):
        assert d.min() > 0
    if label == "FPC":
        assert d[:, 0].min() > 1.7


# Lock the upper module before fitting the cap and rear board from below.
def rear_path(label, parts, fixed, points):
    path = np.vstack(
        [np.linspace(a, b, 60, endpoint=False) for a, b in pairwise(points)]
        + [points[-1]]
    )
    print(label, len(path), "poses")
    distances = sweep(label, parts, fixed, path[:, 1], path[:, 0])
    for k, end in zip(fixed, distances[-1]):
        # Only the PCB may touch its nylon seat at the final pose.
        if label != "rear" or k != "deck":
            assert end > 0, (label, k)
    return distances


fixed = {
    "ring": O["Ring"],
    "deck": O["Deck"],
    "screws": group(screws),
    "upper": group(
        [k for label, keys in upper.items() if label != "deck" for k in keys]
    ),
}
rear_path("cap", ["Btn"], fixed, [(-3, -17), (-3, 0), (0, 0)])
fixed["cap"] = O["Btn"]
rear_path(
    "rear",
    [k for k in rear if k != "Btn"],
    fixed,
    [(-1.8, -17), (-1.8, -0.14), (0, -0.14), (0, 0)],
)
assert gap(O["R_SW1"], O["Btn"]) > 0.1499

for i in (0, 1, 5, 6, 7, 8, 2, 3):
    key = ("RingScrew" if i not in (2, 3) else "BoardScrew") + str(i)
    x, y, z = g[key].bounds.mean(axis=0)
    top = g[key].bounds[0, 2]
    tool = obj(
        tr.creation.cylinder(
            radius=1.90, height=top + 15, sections=96
        ).apply_translation([x, y, (top - 15) / 2])
    )
    installed = rear + screws if i in (2, 3) else [s for s in screws if s != key]
    near = sorted(
        (round(gap(tool, O[k]), 5), k)
        for k in board
        + installed
        + ["Ring", "Deck", "Spk_Lid", "Spk_Driver", "H08_plug", "H06_plug", "H06.1", "H06.2"]
    )
    print(key, "3.8 mm tool", near[:4])
    assert near[0][0] > 0.4

for k in ("H08_plug", "M_plug", "R_plug"):
    for n in ("Deck", "Ring", "BoardScrew0", "BoardScrew1", "M_Q1", "M_R6"):
        assert gap(O[k], O[n]) > 0.1, (k, n)
for j in range(1, 7):
    for n in ("Deck", "Ring", "R_pcb", "M_pcb", "H03", "H04", "E_cell", "Plate"):
        assert gap(O["H01." + str(j)], O[n]) > 0.25, (j, n)
