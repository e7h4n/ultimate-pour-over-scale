from build import *
import numpy as np

m = cq.importers.importStep("Outputs/U116.step").val()
for win in [
    box(-19.6, -12, -104, -96, 13, 19),
    box(-12.25, -8.6, -101, -62, 18.4, 20.3),
]:
    a = m.intersect(win)
    b = load("Float35-U120-R4").intersect(win)
    print("same?", a.Volume(), b.Volume(), a.cut(b).Volume(), b.cut(a).Volume())
for f in m.Faces():
    b = f.BoundingBox()
    if (
        f.geomType() == "CYLINDER"
        and b.xlen < 6
        and b.zlen > 0.4
        and b.xmax < 0
        and -106 < b.ymax < -94
    ):
        print(
            "cyl",
            round(f._geomAdaptor().Radius(), 3),
            np.round([b.xmin, b.xmax, b.ymin, b.ymax, b.zmin, b.zmax], 3),
        )
    if (
        b.ymin < -115.9
        and b.ymax > -116.1
        and f.geomType() == "PLANE"
        and b.ylen < 0.005
    ):
        print("cutplane", f.Area())
print("edges", sorted([e.Length() for e in m.Edges()])[:12])
