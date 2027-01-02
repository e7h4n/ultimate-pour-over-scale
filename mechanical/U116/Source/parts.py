from build import *

# Mounting interface STEP, plus individual purchased or die-cut layers
s = cq.Assembly(name="U116_Seat")
for k in ("U116", "G116", "Base", "FilmL", "FilmR"):
    s.add(
        load(k)
        if k in ("Base", "FilmL", "FilmR")
        else cq.importers.importStep("Outputs/" + k + ".step").val(),
        name=k,
        color=cq.Color(0.22, 0.25, 0.28)
        if k != "G116"
        else cq.Color(0.35, 0.5, 0.6, 0.22),
    )
for i, r in enumerate(
    [
        (51, 55.8, -91, 1),
        (-55.8, -51, -91, 1),
        (-45, -24, 4, 11),
        (-7.5, 7.5, -67, -64),
        (-7.5, 7.5, -31, -28),
        (-47, 47, -139.94, -138.25),
    ]
):
    s.add(
        box(*r, 20.25, 20.65), name="Land_" + str(i), color=cq.Color(0.23, 0.63, 0.68)
    )
for i, x in enumerate([-11.50, 46.90]):
    y = -106.5
    nut = (
        cq.Workplane("XY", origin=(x, y, 18.3))
        .polygon(6, 8 / math.sqrt(3))
        .extrude(1.6)
        .val()
        .cut(cyl(x, y, 18, 20, 1.005))
    )
    s.add(nut, name="M2_AF4_" + str(i), color=cq.Color(0.84, 0.65, 0.25))
    s.add(cyl(x, y, 18.25, 18.3, 2).cut(cyl(x, y, 18, 20, 1.15)), name="PI_" + str(i))
    s.add(
        cyl(x, y, 13.35, 14.85, 1.9).fuse(cyl(x, y, 14.85, 19.85, 1)),
        name="M2x5_" + str(i),
    )
s.add(
    box(-W / 2, W / 2, -124 - H / 2, -124 + H / 2, 20.65 - oca - T, 20.65 - oca),
    name="Panel_REF",
)
s.add(load("Pan_bracket"), name="Pan_bracket")
s.export("Outputs/Seat-REF.step")
a = cq.importers.importStep("Outputs/Seat-REF.step").val()
print("mounting stack only", a.isValid(), len(a.Solids()))
