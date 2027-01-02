from build import *
import numpy as np, trimesh as t, manifold3d as mf, fcl, csv
from itertools import pairwise
from scipy.spatial import cKDTree


def man(m):
    o = mf.Manifold(mf.Mesh64(m.vertices, m.faces.astype("uint64")))
    assert not o.is_empty()
    return o


def tr(m):
    d = m.to_mesh64()
    return t.Trimesh(d.vert_properties[:, :3], d.tri_verts, process=True)


def B(x, X, y, Y, z, Z):
    return t.creation.box([X - x, Y - y, Z - z]).apply_translation(
        [(x + X) * 0.5, (y + Y) * 0.5, (z + Z) * 0.5]
    )


def stepmesh(m):
    v, f = m.tessellate(0.006, 0.08)
    return t.Trimesh(np.array([p.toTuple() for p in v]), f)


def circle(x, y, z, Z, r):
    return t.creation.cylinder(radius=r, height=Z - z, sections=96).apply_translation(
        [x, y, (z + Z) * 0.5]
    )


def tube(x, r=0.28, n=32):
    u = np.gradient(x, axis=0)
    u /= np.linalg.norm(u, axis=1)[:, None]
    a = np.cross(u, [1.0, 0, 0])
    a /= np.linalg.norm(a, axis=1)[:, None]
    b = np.cross(u, a)
    th = np.arange(n) * 2 * np.pi / n
    v = (
        x[:, None, :]
        + r
        * (
            a[:, None, :] * np.cos(th)[None, :, None]
            + b[:, None, :] * np.sin(th)[None, :, None]
        )
    ).reshape(-1, 3)
    j = np.arange(len(v) - n)
    k = j + (j % n < n - 1) - (j % n == n - 1) * (n - 1)
    f = np.vstack([np.c_[j, k, j + n], np.c_[j + n, k, k + n]])
    idx = np.arange(1, n - 1)
    cap = np.c_[idx * 0, idx, idx + 1]
    m = t.Trimesh(v, np.vstack([f, cap[:, ::-1], cap + len(v) - n]), process=False)
    assert m.is_volume
    return m


# Reuse only the unchanged parts. A full checkout must include the C5.8 reference.
import io, subprocess

base_model = subprocess.check_output(
    [
        "git",
        "show",
        "a35e6c855cf34aaf7bd271552ebbd27217af6a31:mechanical/PCB-C5.3/Assembly.glb",
    ],
    cwd=here,
)
s = t.load(io.BytesIO(base_model), file_type="glb", process=False)


def raw(n):
    m = s.geometry[n].copy()
    m.vertices = m.vertices[:, [0, 2, 1]] * [1000, -1000, 1000]
    m.merge_vertices()
    return m


g = {
    n: raw(n)
    for n in s.geometry
    if not n.startswith(("Glue", "RingScrew", "Bar", "H08."))
    and n not in ("Deck", "Ring", "BoardScrew0", "BoardScrew1", "DriverArea")
}
# Raise only the unsupported spans. Endpoints and PCB stay fixed.
for k in [n for n in g if n.startswith("H01.") or n == "H04"]:
    x, y, z = g[k].vertices.T
    if k == "H04":
        dz = 0.25 * np.clip((-x - 8) / 8, 0, 1) * np.clip((x + 52) / 7, 0, 1)
    else:
        dz = 0.4 * np.clip((-y - 91) / 4, 0, 1) * np.clip((103.7 + y) / 3, 0, 1)
    g[k].vertices[:, 2] += dz
# Keep the two harnesses together as they clear the left front bracket.
for k in ("H03", "H04"):
    x, y, z = np.asarray(g[k].vertices).copy().T
    f = (
        np.clip((-x - 9) / 8, 0, 1)
        * np.clip((x + 39) / 10, 0, 1)
        * np.clip((-y - 87) / 7, 0, 1)
    )
    g[k].vertices[:, 0] -= 0.50 * f
    g[k].vertices[:, 2] += 0.22 * f
g["M_pcb"] = stepmesh(
    cq.importers.importStep(str(mechanical / "PCB-C5.3/Main-PCB.step")).val()
)
g["Frame"] = t.load("Checks/U116.stl")
g["G_cover"] = t.load("Checks/G116.stl")
g["AMOLED"] = B(-W / 2, W / 2, -124 - H / 2, -124 + H / 2, 20.65 - oca - T, 20.65 - oca)
g["DisplayBond"] = B(-55.5, 55.5, -137, -111, 20.65 - oca, 20.65)
# Driver tail projection from C5.8, carry only the part below the measured screen envelope.
g["DriverArea"] = B(-1, 13.9, -132.795, -121.045, 18.70, 20.65 - oca - T)
# Provisional step limits, not a second screen
for sign in [-1, 1]:
    x, X = sorted((sign * 52, sign * 55.895))
    g["EndFold" + str(sign)] = B(x, X, -134.35, -113.65, 17.63, 19.30)
g["FrontBond"] = B(-47, 47, -139.94, -138.25, 20.25, 20.65)
for i, r in enumerate(
    [
        (51, 55.8, -91, 1),
        (-55.8, -51, -91, 1),
        (-45, -24, 4, 11),
        (-7.5, 7.5, -67, -64),
        (-7.5, 7.5, -31, -28),
    ]
):
    g["Bond" + str(i)] = B(*r, 20.25, 20.65)
g["ANT_Foam"] = B(-11, 11, -60.7, -34.4, 20.02, 20.65)
for side in ("L", "R"):
    g["Film" + side] = stepmesh(load("Film" + side))
xs = [-11.50, 46.90]
for i, x in enumerate(xs):
    y = -106.5
    g["M2_" + str(i)] = tr(
        man(circle(x, y, 13.35, 14.85, 1.90)) + man(circle(x, y, 14.85, 19.85, 1.0))
    )
    h = t.creation.cylinder(
        radius=4 / np.sqrt(3), height=1.6, sections=6
    ).apply_translation([x, y, 19.10])
    g["Nut_" + str(i)] = tr(man(h) - man(circle(x, y, 18, 20, 1.005)))
    g["PI_" + str(i)] = tr(
        man(circle(x, y, 18.25, 18.30, 2.0)) - man(circle(x, y, 18, 20, 1.15))
    )
pts = {}
for k in csv.DictReader(open(pcb / "Assembly/NFC-guides.csv")):
    pts.setdefault(k["name"], []).append([float(k[q]) for q in "XYZ"])
for k in pts:
    pts[k] = np.array(pts[k])
    g[k] = tube(pts[k])
for i, y in enumerate([-70, -82]):
    g["Guide" + str(i)] = B(-11.18, -9.82, y - 2, y + 2, 18.22, 18.45)
    g["Tape" + str(i)] = B(-12.2, -8.8, y - 2, y + 2, 17.58, 17.66)


def obj(m):
    a = fcl.BVHModel()
    a.beginModel(len(m.faces), len(m.vertices))
    a.addSubModel(np.array(m.vertices, float), np.array(m.faces, np.int32))
    a.endModel()
    return fcl.CollisionObject(a)


O = {k: obj(m) for k, m in g.items()}


def gap(a, b):
    if isinstance(a, str):
        a = O[a]
    if isinstance(b, str):
        b = O[b]
    return fcl.distance(a, b, fcl.DistanceRequest(), fcl.DistanceResult())


def near(m, keys, order=7):
    return sorted((round(gap(m, k), 5), k) for k in keys)[:order]


allkeys = set(g)
main = {k for k in g if k.startswith("M_") and k != "M_plug"}
rear = {"R_pcb", "R_SW1", "R_J1", "R_J2", "R_R1", "R_R2", "R_U1", "R_C1"}
stand = {"R_stem", "R_shoulder", "R_ring", "R_knob", "R_post", "R_key", "R_cushion"}
rigid = {"Plate", "Feet", "A02_Film", "A03_Center", "A04_Center"}
sensor = {k for k in g if k.startswith(("B0", "C0", "D0", "K_", "N_"))}
wires = {k for k in g if k.startswith(("H08.", "Guide", "Tape"))}
upper = (
    {"PI_0", "PI_1", "ANT_Foam"}
    | main
    | {
        "G_cover",
        "DisplayBond",
        "AMOLED",
        "C54_FPC",
        "DriverArea",
        "Panel_BTB",
        "EndFold-1",
        "EndFold1",
        "Nut_0",
        "Nut_1",
        "ANT_1462360111",
    }
)
frame = {k for k in g if k.startswith("Bond")} | {
    "Frame",
    "FilmL",
    "FilmR",
    "FrontBond",
}
if __name__ == "__main__":
    for k in (
        "Frame",
        "G_cover",
        "Plate",
        "H08.1",
        "H08.2",
        "EndFold1",
        "C54_FPC",
        "AMOLED",
        "C01_PanBracket",
        "Btn",
        "K_pins",
        "A02_Film",
        "M2_0",
        "Nut_0",
        "M2_1",
        "Nut_1",
    ):
        print(k, near(k, allkeys - {k}, 14))
    print("static clashes")
    a = man(g["Frame"])
    for k in allkeys - {"Frame"}:
        if gap(k, "Frame") < 0.0001:
            try:
                print(k, round((a ^ man(g[k])).volume(), 7))
            except:
                print(k, "mesh")
