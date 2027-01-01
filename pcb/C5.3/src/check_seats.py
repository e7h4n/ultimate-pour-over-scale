"""C5.6 PA12 landing checks using the exported solids, mm."""

from fit_guides import cq, step, trimesh, mech
from preassembly import bonds

n, f = step("Parts/Frame-Nylon"), step("CNC/Frame")
assert len(n.Solids()) == 1 and n.isValid()
stl = trimesh.load(mech / "Parts/Frame-Nylon.stl")
assert stl.is_volume and stl.body_count == 1
print("PA12 valid, watertight. Volume STEP/STL", n.Volume(), stl.volume, flush=True)
for z in (24, 10, 3, 1.5, 0.7, 0.3, 0.2, 0.1, 0.05, 0.01, 0):
    pose = n.translate((0, 0, z))
    v = pose.intersect(f).Volume()
    d = pose.distance(f)
    print(
        "PA12 to frame at Z offset",
        z,
        "volume",
        round(v, 6),
        "gap",
        round(d, 5),
        flush=True,
    )
    assert abs(v) < 1e-5 and (not z or d > 0)
for k, pad in bonds():
    for part, z in ((n, 0.20), (f, -0.20)):
        assert pad.intersect(part).Volume() < 1e-6
        assert (
            abs(pad.translate((0, 0, z)).intersect(part).Volume() - pad.Volume()) < 1e-5
        )
    print(k, "contact area each face", round(pad.Volume() / 0.2, 3))
for i in (5, 6, 7, 8):
    s = step("Parts/RingScrew" + str(i))
    x, y, _ = s.BoundingBox().center.toTuple()
    tool = cq.Solid.makeCylinder(1.9, 25.7, (x, y, -15))
    print(
        i,
        "head sweep to nylon / frame",
        round(tool.distance(n), 4),
        round(tool.distance(f), 4),
    )
    for part in (n, f):
        assert tool.distance(part) > 0.4 and s.intersect(part).Volume() < 1e-5
