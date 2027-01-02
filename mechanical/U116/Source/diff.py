from build import *
import numpy as np

m = cq.importers.importStep("Outputs/U116.step").val()
# Compare the full generated solid with the published frame, including both reliefs.
reference = cq.importers.importStep(str(mechanical / "CNC/Frame.step")).val()
for a, b in [(m, reference), (reference, m)]:
    delta = a.cut(b).Volume()
    print("unmatched volume (mm^3)", delta)
    assert abs(delta) < 1e-5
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
