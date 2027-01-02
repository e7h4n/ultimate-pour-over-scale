"""Generate C5.8 from the released C5.7 solids, all coordinates in mm."""

import subprocess
import tempfile

from fit_guides import Path, box, cq, mech, step


def source(rev, path):
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "stock.step"
        p.write_bytes(subprocess.check_output(["git", "show", f"{rev}:mechanical/{path}.step"]))
        return cq.importers.importStep(str(p)).val()


def stock(part):
    return source("3b39bfb", "Parts/" + part)


def export(part, path, stl=False):
    part = part.clean()
    assert part.isValid() and len(part.Solids()) == 1
    cq.exporters.export(part, str(mech / (path + ".step")))
    if stl:
        part.exportStl(str(mech / (path + ".stl")), tolerance=0.008,
                       angularTolerance=0.09, relative=False)


def build():
    frame = source("7c76ede", "CNC/Frame")
    nylon = source("7c76ede", "Parts/Frame-Nylon")
    # Internal relief for the last insertion of the cell. Stop at the skin.
    nylon = nylon.cut(box(39.95, -99, 12.55, 8, 10, 10))
    for index, sign in enumerate((-1, 1)):
        x, y = sign * 50.6, -100.9

        def cylinder(r, z, h):
            return cq.Solid.makeCylinder(r, h, (x, y, z))

        def ear(r, end, z, h):
            return cylinder(r, z, h).fuse(
                box((x + sign * end) / 2, y, z + h / 2, end - abs(x), 2*r, h)
            )

        # Retire both blind holes with their old projecting ears. Leave the bevel intact.
        frame = frame.cut(box(sign * 49.85, -124.2, 14.45, 7.7, 6.6, 5.9))
        lug = ear(2.5, 55.95, 14.3, 2.5).fuse(
            box(sign * 54.725, y, 14.225, 2.45, 5, 1.55)
        )
        frame = frame.fuse(lug.cut(cylinder(1.16, 12, 6)))
        nylon = nylon.cut(ear(2.85, 55.97, 12, 4.8))
        nylon = nylon.fuse(cylinder(2.5, 16.8, 1.2)).cut(cylinder(0.825, 16.4, 3.35))
        screw = step(f"Parts/RingScrew{5+index}").translate((0, y - 6.6, 2.3))
        export(screw, f"Parts/RingScrew{index}")

    export(frame, "CNC/Frame", True)
    export(nylon, "Parts/Frame-Nylon", True)


if __name__ == "__main__":
    build()
