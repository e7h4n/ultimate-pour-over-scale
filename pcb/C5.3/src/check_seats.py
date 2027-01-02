"""C5.8 PA12 landing checks using the exported solids, mm."""

from fit_guides import box, cq, mech, step, trimesh
from preassembly import stock, source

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
# Use the actual corner section and the new fastener seats.
for sign in (-1, 1):
    x = sign * 52.85
    section = cq.Edge.makeLine((x, -138.379, 14), (x, -138.379, 22)).intersect(n)
    edges = section.Edges()
    assert len(edges) == 1 and 1.21 < edges[0].Length() < 1.23
    print("Corner X", x, "PA12 thickness", round(edges[0].Length(), 4))
    probe = cq.Edge.makeLine((sign * 52.1, -100.9, 14), (sign * 52.1, -100.9, 20))
    assert probe.intersect(f).distance(probe.intersect(n)) < 1e-6
    print("Front bearing face at Z16.8 seated", sign)
# Only the two interior ear regions may differ from the old shell.
old = source("7c76ede", "CNC/Frame")
for d in (old.cut(f), f.cut(old)):
    for sign in (-1, 1):
        if not d.Solids():
            break
        d = d.cut(box(sign*50, -124.2, 14.25, 8, 5.3, 4.6))
        if not d.Solids():
            break
        d = d.cut(box(sign*52, -100.9, 15.2, 8, 5.1, 3.7))
    print("Al change outside ear regions mm3", d.Volume())
    assert d.Volume() < 1e-5
display = step("Parts/REF_AMOLED")
print("PA12 to display", round(n.distance(display), 4))
assert n.distance(display) >= 0.3999
for key in (
    "PCB-C5.3/Main-PCB",
    "PCB-C5.3/Rear-PCB",
    "Parts/BoardScrew0",
    "Parts/BoardScrew1",
):
    assert n.intersect(step(key)).Volume() < 1e-5, key

cap = step("Parts/REF_Btn")
assert cap.isValid() and len(cap.Solids()) == 1
original = stock("REF_Btn")
assert cap.cut(original).Volume() < 1e-6
removed = original.cut(cap)
assert removed.Volume() > 0 and removed.BoundingBox().ymax <= 10.15001
switch = (
    cq.importers.importStep("Rear/Bodies/SW1_XKB5858.step")
    .val()
    .translate((-43.5, 2.7, 10.85))
)
print(
    "SW1 to cap",
    round(switch.distance(cap), 4),
    "inner pocket mm3",
    round(removed.Volume(), 4),
)
assert switch.distance(cap) >= 0.1499 and switch.intersect(cap).Volume() < 1e-6
for i in (0, 1, 5, 6, 7, 8):
    s = step("Parts/RingScrew" + str(i))
    x, y, _ = s.BoundingBox().center.toTuple()
    tool = cq.Solid.makeCylinder(1.9, 15 + s.BoundingBox().zmin, (x, y, -15))
    print(
        i,
        "head sweep to nylon / frame",
        round(tool.distance(n), 4),
        round(tool.distance(f), 4),
    )
    for part in (n, f):
        assert tool.distance(part) > 0.4 and s.intersect(part).Volume() < 1e-5
