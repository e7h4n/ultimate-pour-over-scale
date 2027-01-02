from path import *

printing = here / "Print/U116-A1mini.3mf"
gauge = here / "Print/Board-gauge.3mf"
newboard = mechanical / "PCB-C5.3/Main-PCB.step"
plate = t.load(gauge, force="mesh")
print("board gauge", plate.bounds, plate.is_volume, plate.body_count)
assert (
    plate.is_volume
    and plate.body_count == 1
    and np.allclose(plate.extents, [87, 32.5, 1.6])
)
previous_mesh, previous_object = g["M_pcb"], O["M_pcb"]
g["M_pcb"] = stepmesh(cq.importers.importStep(str(newboard)).val())
m = t.load(printing, force="mesh")
print("frame", m.bounds, m.is_volume, m.body_count)
m.vertices = (m.vertices - [90, 26.15, 20.65]) * [1, -1, -1]
g["Print"] = m
for k in ["M_pcb", "Print"]:
    O[k] = obj(g[k])
metal = man(m)
for k in [
    "M_pcb",
    "M_J9",
    "M_J3",
    "M_C14",
    "M_J1",
    "H08_plug",
    "H08.1",
    "H08.2",
    "C54_FPC",
    "EndFold1",
    "AMOLED",
    "G_cover",
    "Nut_0",
    "Nut_1",
    "M2_0",
    "M2_1",
]:
    d = gap("Print", k)
    print(
        k,
        round(d, 6),
        "overlap mm3",
        round((metal ^ man(g[k])).volume(), 6) if d < 0.001 else 0,
    )
print("closest mounted elements", near("Print", main - {"M_pcb"}))
ztest("dry assembly", upper, {"Print"}, 24)

# Leave the shared assembly unchanged for subsequent checks.
del g["Print"], O["Print"]
g["M_pcb"], O["M_pcb"] = previous_mesh, previous_object
