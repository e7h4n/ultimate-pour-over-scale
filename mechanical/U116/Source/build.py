"""Float 35 U116. Run from package root. All coordinates in mm, positive Z towards glass."""

import cadquery as cq, os, math
from pathlib import Path

os.chdir(Path(__file__).resolve().parents[1])
here = Path.cwd()
mechanical = here.parent
pcb = mechanical.parent / "pcb/C5.3"
for k in ("Outputs", "Checks", "Print"):
    (here / "build" / k).mkdir(parents=True, exist_ok=True)
os.chdir(here / "build")
shorten = 0.30
W, H, T = 111.79, 27.42, 1.33
oca = 0.02


def load(n):
    folder = here / "Source/inputs"
    if n in ("Pan_bracket", "FilmL", "FilmR"):
        folder = mechanical / "Parts"
    if n == "Base":
        folder = mechanical / "CNC"
    return cq.importers.importStep(str(folder / (n + ".step"))).val()


def box(x, X, y, Y, z, Z):
    return cq.Solid.makeBox(X - x, Y - y, Z - z, (x, y, z))


def cyl(x, y, z, Z, r):
    return cq.Solid.makeCylinder(r, Z - z, (x, y, z))


def rounded(x, X, y, Y, z, Z, r):
    return (
        cq.Workplane("XY", origin=((X + x) / 2, (y + Y) / 2, z))
        .rect(X - x, Y - y)
        .extrude(Z - z)
        .edges("|Z")
        .fillet(r)
        .val()
    )


def test(m, n):
    print(n, len(m.Solids()), m.isValid(), round(m.Volume(), 5), flush=True)
    assert len(m.Solids()) == 1 and m.isValid()
    return m


def trim(m, d):
    if not d:
        return m
    f = m.intersect(box(-80, 80, -180, -116 - d, -5, 30)).translate((0, d, 0))
    b = m.intersect(box(-80, 80, -116, 30, -5, 30))
    return test(f.fuse(b).clean(), "trim")


def out(m, n):
    test(m, n).exportStep("Outputs/" + n + ".step")
    a = test(cq.importers.importStep("Outputs/" + n + ".step").val(), n + " roundtrip")
    a.exportStl(
        "Checks/" + n + ".stl", tolerance=0.004, angularTolerance=0.052, relative=False
    )
    return a


def frame(printing=False):
    m = trim(load("PrintFrame" if printing else "CNC"), shorten)
    r = load("Float35-U120-R4")
    # Only import positive material in the two restricted windows.
    for n, win in [
        ("blend", box(-19, -14.9, -103, -100.65, 14.85, 18.45)),
        ("web", box(-12.25, -8.6, -101, -62, 18.45, 20.25)),
    ]:
        local = r.intersect(win)
        if n == "web" and printing:
            local = local.fuse(local.translate((0, 0, 0.4))).clean()
        print(n, "delta", local.cut(m).Volume())
        m = test(m.fuse(local).clean(), n)
    # Upper and lower reliefs from glass side, symmetric for cable orientation
    for i in (-1, 1):
        x, X = sorted([i * 52.8, i * 56.28])
        m = m.cut(rounded(x, X, -135.65, -110.5, 17.25, 23, 1.0))
        m = m.cut(cyl(i * 55.56, -137.37, 18.96, 23, 0.8))
    return test(m.clean(), "relief")


if __name__ == "__main__":
    out(trim(load("Glass"), shorten), "G116")
    out(frame(), "U116")

    out(
        box(-W / 2, W / 2, -124 - H / 2, -124 + H / 2, 20.65 - oca - T, 20.65 - oca),
        "REF_AMOLED",
    )
    out(box(-55.5, 55.5, -137, -111, 20.65 - oca, 20.65), "REF_DisplayBond")
    out(box(-1, 13.9, -132.795, -121.045, 18.70, 20.65 - oca - T), "REF_DriverArea")
