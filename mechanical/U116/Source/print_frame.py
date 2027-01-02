from build import *
import numpy as np, trimesh as t

m = frame(printing=True)
p = "Print/U116-A1mini"
m.exportStep(p + ".step")
m = test(cq.importers.importStep(p + ".step").val(), "read")
for x in [-11.50, 46.90]:
    print("bore", m.intersect(cyl(x, -106.5, 13, 19, 1.249)).Volume())
m = m.rotate((0, 0, 0), (1, 0, 0), 180).translate((90, 26.15, 20.65))
m.exportStl(p + ".stl", tolerance=0.005, angularTolerance=0.075, relative=False)
a = t.load(p + ".stl")
print("STL", a.bounds, a.is_volume, a.body_count, len(a.faces), a.volume, flush=True)
assert a.is_volume and a.body_count == 1
a.export(p + ".3mf")
b = t.load(p + ".3mf", force="mesh")
print("3MF", b.bounds, b.is_volume, b.body_count, b.volume)
assert (
    b.is_volume
    and b.body_count == 1
    and np.allclose(b.extents, [116, 155.7, 16.4], atol=0.001)
)
print("bed area", abs(b.area_faces[b.triangles[:, :, 2].max(1) < 0.0001].sum()))
base = cq.importers.importStep("Outputs/U116.step").val()
testm = cq.importers.importStep(p + ".step").val()
print("metal removed", base.cut(testm).Volume())
for u in testm.cut(base).Solids():
    bb = u.BoundingBox()
    print("added", round(u.Volume(), 4), round(bb.zmin, 5), round(bb.zmax, 5))
