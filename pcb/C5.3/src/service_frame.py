"""Build service pocket, toe joints and side fasteners from the C5.4 datum."""

import subprocess
import tempfile
from pathlib import Path

import cadquery as c

from fit_guides import box, mech


def base(name):
    with tempfile.TemporaryDirectory() as td:
        file = Path(td) / "original.step"
        file.write_bytes(
            subprocess.check_output(
                ["git", "show", "3b39bfb:mechanical/" + name + ".step"]
            )
        )
        return c.importers.importStep(str(file)).val()


def cyl(x, y, r, z, h):
    return c.Solid.makeCylinder(r, h, (x, y, z))


def save(s, key, mesh=False):
    assert s.isValid() and len(s.Solids()) == 1, key
    s.exportStep(str(mech / (key + ".step")))
    if mesh:
        s.exportStl(
            str(mech / (key + ".stl")),
            tolerance=0.015,
            angularTolerance=0.1,
            relative=False,
        )


def report(a, b, tag):
    q = a.intersect(b)
    print(
        tag,
        round(q.Volume(), 5),
        [
            (round(s.Volume(), 3), tuple(round(x, 2) for x in s.Center().toTuple()))
            for s in q.Solids()
            if s.Volume() > 0.001
        ][:8],
        flush=True,
    )


f = base("CNC/Frame")
n = base("Parts/Frame-Nylon")
# Locally keep stock outside the ramp for a blind top-milled service recess.
# Reinforcement meets the existing slope at Z=~14 and blends towards the foot.
rib = (
    c.Workplane("YZ", origin=(7.0, 0, 0))
    .polyline(
        [
            (-137.9, 15.9),
            (-136.2, 14.2),
            (-136.2, 8.3),
            (-134, 7),
            (-127.9, 7),
            (-127.1, 7.4),
            (-137.8, 16.3),
        ]
    )
    .close()
    .extrude(13.2)
    .val()
)
f = f.fuse(rib)
recess = (
    c.Workplane("XY")
    .box(10.2, 12, 15)
    .edges("|Z")
    .fillet(1)
    .translate((13.6, -128.65, 15.8))
    .val()
)
f = f.cut(recess).clean()
for i, sg in enumerate((-1, 1)):
    x = 50.2 * sg
    y = -96
    # Retire the blind lug, clear of the outer skin.
    f = f.cut(box(50.85 * sg, -124.2, 14.25, 7.9, 5.24, 4.54))
    lug = cyl(x, y, 2.6, 12, 2.5).fuse(box(x + 2.7 * sg, y, 13.25, 5.4, 5.2, 2.5))
    f = f.fuse(lug).cut(cyl(x, y, 1.125, 11.8, 3)).clean()
    n = (
        n.cut(lug)
        .fuse(cyl(x, y, 2.5, 14.5, 3.35))
        .cut(cyl(x, y, 0.825, 14, 3.55))
        .clean()
    )
    screw = base("Parts/RingScrew" + str(i)).translate((0, 28.2, 0))
    save(screw, "Parts/RingScrew" + str(i))
    assert cyl(x, y, 1.90, -5, 15.70).distance(f) > 0.8
    report(cyl(x, y, 1.90, -5, 17), f, "access")
    report(screw, n, "nylon thread datum")
    # Interrupted front grooves with a forward tongue on each cheek.
    X = sg * 51.75
    n = n.cut(box(X, -135.2, 14.75, 5.1, 5.8, 6.9))
    stop = box(X, -134.75, 15.93, 4.6, 2.5, 3.4)
    f = f.fuse(stop).cut(box(X, -133.75, 15.96, 5, 2.15, 1.78)).clean()
    tooth = box(X, -133.25, 15.77, 3.95, 2.55, 0.94)
    stem = box(X, -132.84, 16.85, 3.95, 0.82, 3.10)
    n = n.fuse(tooth, stem).clean()
    report(f, n, "joint")
for shape, key in [(f, "CNC/Frame"), (n, "Parts/Frame-Nylon")]:
    print(
        key, shape.isValid(), [round(s.Volume(), 4) for s in shape.Solids()], flush=True
    )
    save(shape, key, True)
