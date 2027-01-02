from model import *
import json


def finish(k):
    if k == "Frame":
        return "424954", 0.7, 0.48, 255
    if k == "G_cover":
        return "182432", 0.17, 0.22, 125
    if k == "Plate":
        return "333d49", 0.65, 0.58, 255
    if k == "AMOLED":
        return "141923", 0.28, 0.23, 255
    if k.startswith(
        ("Bond", "FrontBond", "DisplayBond", "Tape", "Guide", "PI_", "Film")
    ):
        return "83cbcc", 0.1, 0.6, 190
    if k.startswith(("C54", "EndFold", "Panel_BTB", "Driver", "H08.1")):
        return "f3a339", 0.2, 0.45, 255
    if k.startswith(("H08.2", "H08_plug")):
        return "39e7e4", 0.2, 0.43, 255
    if k.startswith(("M2_", "Nut_", "ANT_14")):
        return "e2ba70", 0.64, 0.33, 255
    if k.endswith("pcb"):
        return "186a61", 0.28, 0.5, 255
    if k.startswith(("M_J", "R_J", "H0", "P3", "P4")):
        return ("c4c9c8" if not k.startswith("H0") else "628fcd"), 0.08, 0.52, 255
    if k.startswith(("M_", "R_", "Feet", "Spk", "Btn", "E_foam", "ANT_Foam")):
        return "303640", 0.22, 0.58, 255
    if k.startswith(("E_", "B01", "C01", "D01")):
        return ("8795a3" if k != "E_cell" else "536171"), 0.53, 0.44, 255
    return "c5cace", 0.48, 0.45, 255


sc = t.Scene()
meta = {}
# Keep the viewer's stable mesh order independently of the input archive.
order = json.loads((here / "groups.json").read_text())
assert set(order) == set(g) - stand
for n in order:
    m = g[n]
    c, metal, r, alpha = finish(n)
    a = t.Trimesh(
        m.vertices[:, [0, 2, 1]] * [0.001, 0.001, -0.001], m.faces, process=False
    )
    a = t.graph.smooth_shade(a, angle=0.61)
    a.visual = t.visual.TextureVisuals(
        material=t.visual.material.PBRMaterial(
            baseColorFactor=[*bytes.fromhex(c), alpha],
            metallicFactor=metal,
            roughnessFactor=r,
            alphaMode="BLEND" if alpha < 255 else "OPAQUE",
            doubleSided=True,
        )
    )
    sc.add_geometry(a, node_name=n, geom_name=n)
    meta[n] = (
        "glass"
        if n
        in [
            "G_cover",
            "DisplayBond",
            "AMOLED",
            "ANT_Foam",
            "ANT_1462360111",
            "DriverArea",
        ]
        or n.startswith("EndFold")
        else "top"
        if n in upper
        else "frame"
        if n in frame
        else "base"
        if n in rigid
        else "sensor"
        if n in sensor
        else "nfc"
        if n in wires | {"H08_plug"}
        else "core"
    )
sc.export("Outputs/Float35.glb", include_normals=True)
json.dump(meta, open("Outputs/groups.json", "w"))
print("meshes", len(meta), "bounds m", sc.bounds)
a = t.load("Outputs/Float35.glb", process=False)
assert len(a.geometry) == len(meta) == 292
