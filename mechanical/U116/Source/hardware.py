from path import *
from shapely.geometry import LineString

m = cq.importers.importStep("Outputs/U116.step").val()
print("OCC thread pilots")
for f in m.Faces():
    if f.geomType() != "CYLINDER":
        continue
    b = f.BoundingBox()
    if abs(f._geomAdaptor().Radius() - 0.85) < 0.001 and b.zlen > 1:
        print("hole", np.round([b.xmin, b.xmax, b.ymin, b.ymax, b.zmin, b.zmax], 4))
print("RF and rear")
for k in ("R_J1", "M_U1", "M_J6", "H05.1", "H05.2"):
    print(
        k, g[k].bounds, near(k, frame | rigid | {"G_cover", "C01_PanBracket", "M2_0"})
    )
s = g["R_J1"].section([0, 1, 0], [0, 12.9, 0])
for v in s.discrete:
    print("USB shell", np.round(LineString(v[:, [0, 2]]).simplify(0.035).bounds, 3))
pad = stepmesh(
    cq.Workplane("XY")
    .box(8.4, 7, 2.56)
    .edges("|Y")
    .fillet(1.23)
    .val()
    .translate((-30, 11.25, 12.5))
)
path(
    "USB nominal shell", pad, frame | rear - {"R_J1"} | {"Btn"}, [(0, 12, 0), (0, 0, 0)]
)
print("H05 exit points near J6")
for k in ("H05.1", "H05.2"):
    p = g[k].vertices
    v = p[p[:, 1] < -104.95]
    print(v.min(0), v.max(0))
print("main count", len(main))
print(
    "closest components to metal",
    sorted((round(gap(k, "Frame"), 5), k) for k in main)[:14],
)
print("fastener clearance antenna and load hardware")
for n in [
    "K_screws",
    "C02_Pan",
    "C03_Pan",
    "D02_Post",
    "D03_Post",
    "A03_Center",
    "A04_Center",
]:
    print(n, near(n, {"Frame", "G_cover", "Plate", "ANT_1462360111", "H08.1", "H08.2"}))
print("small edges")
for e in m.Edges():
    if e.Length() < 0.01:
        print(e.Length(), e.Center().toTuple())
