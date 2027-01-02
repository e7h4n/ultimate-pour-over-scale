"""Build a reference GLB using the original common mechanical nodes.
Run from pcb/C5.3 after fit_guides.py. Mechanical coordinates mm -> glTF m.
"""

import io
import subprocess

import numpy as np
import trimesh

from fit_guides import Path, box, cos, cq, csv, flex, mech, pi, sin, step

base = subprocess.check_output(
    [
        "git",
        "show",
        "c7129ddd2997c74eb42398cbc4267b8961b147e9:mechanical/PCB-C5.3/Assembly.glb",
    ]
)
old = trimesh.load(io.BytesIO(base), file_type="glb", force="scene")
out = trimesh.Scene()
for n in old.graph.nodes_geometry:
    if n.startswith(
        (
            "M_",
            "H07",
            "H01.",
            "PH_tail",
            "Mini_",
            "RF_",
            "NFC_",
            "C53_",
            "H02.",
            "R_D",
            "R_F",
            "R_pin",
        )
    ) or n in [
        "Deck",
        "Ring",
        "Wire_saddle",
        "Wire_bond",
        "Btn",
        "RingScrew0",
        "RingScrew1",
        "R_plug",
        "Glue1",
        "BoardScrew0",
        "BoardScrew1",
        "R_C1",
        "R_R1",
        "R_R2",
        "R_SW1",
        "R_J1",
        "R_J2",
        "R_pcb",
    ]:
        continue
    matrix, name = old.graph[n]
    out.add_geometry(
        old.geometry[name].copy(), node_name=n, geom_name=n, transform=matrix
    )


# Set back the front glue edge to stay on the relieved internal PA12 land.
front_bead = out.geometry["Glue4"].vertices
front_bead[:, 2] = 0.13838 + (front_bead[:, 2] - 0.13838) * 1.82 / 2.12


def place(name, mesh, col):
    mesh.vertices = np.array(mesh.vertices)[:, [0, 2, 1]] * [0.001, 0.001, -0.001]
    mesh.visual.vertex_colors = list(bytes.fromhex(col)) + [255]
    out.add_geometry(mesh, geom_name=name, node_name=name)


def put(name, s, col):
    v, t = s.tessellate(0.018, 0.11)
    place(name, trimesh.Trimesh([v0.toTuple() for v0 in v], t), col)


# Keep the unmodified glass and base nodes. Rebuild the inside of the ring from STEP.
put("Ring", step("CNC/Frame"), "2e3034")
for i in (0, 1):
    put(f"RingScrew{i}", step(f"Parts/RingScrew{i}"), "9e9ea4")

# H03/H04 use the current board's socket axes. Existing lead ends remain
# within the rectangular mating envelopes, with no claim of latch accuracy.
for part, offset in [("P3", 1.30), ("P4", 2.30)]:
    out.geometry[part].apply_translation([0, 0, -offset / 1000])

# JST SH housing without protrusions. Nominal shoulder and nose dimensions
# from eSH.pdf. The board header is XY, so physical mating still needs a sample.
put("H06_plug", box(40.175, -120.65, 15.11, 1.9, 3, 2.8).fuse(
    box(42.675, -120.65, 15.11, 3.1, 3, 2.1)).clean(), "f4f1e4")
for k in ("H06.1", "H06.2"):
    vertices = out.geometry[k].vertices
    x = vertices[:, 0] * 1000
    at_plug = vertices[:, 2] > 0.115
    ramp = np.clip((x - 27) / 12, 0, 1) * at_plug
    vertices[:, 2] -= ramp * 0.0023
    vertices[:, 1] += np.clip((x - 37) / 2, 0, 1) * at_plug * 0.00065

# J3: nominal tail envelope in the seated position. No live battery before step 15.
put("H02_plug", box(39.95, -102.35, 14.85, 4.3, 3.4, 2.95), "f4f1e4")
put("Btn", step("Parts/REF_Btn"), "a4b0b4")
put("R_plug", box(-34.6, -2.85, 11.72, 5.8, 1.1, 1.45), "414242")
put("M_plug", box(-30.15, -104.25, 15.78, 5.8, 1.1, 1.45), "414242")
put("Deck", step("Parts/Frame-Nylon"), "40414a")
for i in ("BoardScrew0", "BoardScrew1"):
    put(i, step("Parts/" + i), "9e9ea4")
for i, (l, h) in enumerate([(-67.1, -62.2), (-32.9, -27.9)]):
    put(["Glue1", "Glue1b"][i], box(0, (l + h) / 2, 20.45, 15.2, h - l, 0.4), "a4c5df")
put("ANT_1462360111", box(0, -47.55, 19.885, 23, 27.3, 0.27), "ab6629")
put("H08_plug", box(-7.15, -106.82, 16.15, 4.6, 4.97, 1.0), "eee9d4")
put("C54_FPC", flex(), "de8c32")
put("Panel_BTB", box(12.1, -130.15, 16.25, 2, 6.8, 0.2), "272629")
for name, sgn in [("H08.1", 1), ("H08.2", -1)] + [
    ("H01." + str(i), i) for i in range(1, 7)
]:
    rows = np.array(
        [
            [float(d[x]) for x in "XYZ"]
            for d in csv.DictReader(
                Path(
                    "Assembly/NFC-guides.csv"
                    if name.startswith("H08")
                    else "Assembly/H01-guides.csv"
                )
                .read_text()
                .splitlines()
            )
            if d["name"] == name
        ]
    )
    # Use parallel transport to avoid twisting the cross-section at the lower turn.
    v = []
    tri = []
    u = np.array([1.0, 0.0, 0.0])
    for j, (p, t) in enumerate(zip(rows, np.gradient(rows, axis=0))):
        t /= np.linalg.norm(t)
        u = u - t * np.dot(t, u)
        u /= np.linalg.norm(u)
        w = np.cross(t, u)
        for i in range(12):
            a = i * pi / 6
            v.append(p + 0.28 * (cos(a) * u + sin(a) * w))
            if j:
                f = j * 12 + i
                g = j * 12 + (i + 1) % 12
                tri.extend([[f - 12, g - 12, g], [f - 12, g, f]])
    place(
        name,
        trimesh.Trimesh(v, tri),
        ("be7d34" if sgn > 0 else "6f4129")
        if name.startswith("H08")
        else ["28282a", "be4545", "28282a", "348f65", "dddcd9", "bba03f"][sgn - 1],
    )
for board, prefix, x0, y0, z0 in [
    ("Main", "M_", -37.4, -104, 16.65),
    ("Rear", "R_", -48.2, 12.6, 10.85),
]:
    put(prefix + "pcb", step("PCB-C5.3/" + board + "-PCB"), "164e49")
    for row in csv.DictReader(
        Path(board + "/BOM.csv").read_text(encoding="utf-8-sig").splitlines()
    ):
        r = row["Ref"]
        if r.startswith(("NT", "TP")):
            continue
        x = x0 + float(row["X"])
        y = y0 - float(row["Y"])
        w, h, z = (float(row[k]) for k in ["W", "D", "Zmax_nom"])
        file = Path(board) / "Bodies" / (r + "_" + row["Land"] + ".step")
        if file.exists():
            ob = cq.importers.importStep(str(file)).val()
            if row["Face"] == "B":
                ob = ob.rotate((0, 0, 0), (1, 0, 0), 180)
            ob = ob.translate((x, y, z0))
        else:
            ob = box(x, y, z0 + z / 2, w, h, z)
        col = {"U3": "999a9d", "J1": "252420"}.get(
            r,
            {
                "R": "3d4042",
                "C": "b99c6e",
                "J": "edeadf",
                "Y": "adb3bd",
                "L": "666975",
            }.get(r[0], "303039"),
        )
        put(prefix + r, ob, col)
print(len(out.geometry))
p = mech / "PCB-C5.3/Assembly.glb"
out.export(p)
scene = trimesh.load(p, force="scene")
assert len(scene.geometry) == len(out.geometry)
assert not any(k.startswith(("Mini_", "H07", "PH_tail")) for k in scene.geometry)
print(len(scene.geometry), scene.bounds)
for k in [
    "M_pcb",
    "R_pcb",
    "M_J9",
    "M_J1",
    "M_U16",
    "C54_FPC",
    "M_J3",
    "Deck",
    "Glue1",
    "H08.1",
]:
    print(k, (scene.geometry[k].bounds * 1000).round(2).tolist())
