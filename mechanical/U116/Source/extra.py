from path import *

for k in [
    "M_J9",
    "M_C14",
    "M_J3",
    "M_J1",
    "M_pcb",
    "H06_plug",
    "R_J1",
    "R_SW1",
    "R_J2",
    "ANT_1462360111",
    "D01_PostSocket",
    "B01_Beam",
    "E_cell",
    "E_terminal",
    "R_plug",
    "M_plug",
    "H05.1",
    "H05.2",
    "H01.1",
    "H01.6",
]:
    print(k, "Frame", round(gap(k, "Frame"), 5), "film", near(k, {"FilmL", "FilmR"}, 1))
for k, v in pts.items():
    print(k, "length", np.linalg.norm(np.diff(v, axis=0), axis=1).sum())
ztest("J7 top prefit", {"H06_plug"}, frame, 24)
for k in ["H06.1", "H06.2"]:
    ztest(k, {k}, frame, 24)
for k, q in [("R_plug", -1), ("M_plug", 1)]:
    path(
        k,
        {k},
        frame | main | rear - {"R_J2"} - set()
        if q == -1
        else frame | rear | main - {"M_J2"},
        [(0, q * 4, -18), (0, q * 4, 0), (0, 0, 0)],
    )
for x, y in [(-16.43, -99.05), (-16.43, -53.13), (16.43, -99.05), (16.43, -53.13)]:
    print(
        "K driver",
        x,
        y,
        near(
            obj(circle(x, y, -18, 7.65, 2)), allkeys - rigid - {"K_screws", "K_pins"}, 3
        ),
    )
for d in [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.58]:
    for deg in [-0.2, -0.1, 0.1, 0.2]:
        R = t.transformations.rotation_matrix(np.deg2rad(deg), [0, 1, 0])[:3, :3]
        O["Plate"].setRotation(R)
        O["Plate"].setTranslation(np.array([0.0, 0.0, d]))
        print(
            "tilt",
            deg,
            d,
            near(
                "Plate",
                set(
                    k
                    for k in g
                    if k.startswith(
                        ("H0", "D0", "Frame", "E_", "M2_", "BoardScrew", "Spk_")
                    )
                ),
                3,
            ),
        )
O["Plate"].setRotation(np.eye(3))
O["Plate"].setTranslation(np.zeros(3))
for k in [
    "H03",
    "H04",
    "H01.1",
    "H01.6",
    "PI_0",
    "PI_1",
    "Nut_0",
    "Nut_1",
    "ANT_Foam",
    "EndFold-1",
]:
    print(k, near(k, allkeys - {k}, 12))
for key in ["Base", "Pan_bracket"]:
    step = load(key)
    print(key, step.isValid(), len(step.Solids()), step.Volume())
    alt = stepmesh(step)
    print(alt.bounds, near(obj(alt), {"H08.1", "H08.2", "H01.1", "H04", "Frame"}))
