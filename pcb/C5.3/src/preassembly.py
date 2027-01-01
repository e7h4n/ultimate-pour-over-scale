"""Edit the internal PA12 fit only. Never re-export the aluminium."""

import subprocess
import tempfile
from fit_guides import Path, box, cq, mech, step


def bonds():
    for side, sign in (("L", -1), ("R", 1)):
        yield "FrontBond_" + side, box(sign * 52.85, -124.2, 16.60, 2.6, 4.1, 0.20)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "stock.step"
        path.write_bytes(
            subprocess.check_output(
                ["git", "show", "3b39bfb:mechanical/Parts/Frame-Nylon.step"]
            )
        )
        nylon = cq.importers.importStep(str(path)).val()
    frame = step("CNC/Frame")
    for sign in (-1, 1):
        # Leave both pockets open outboard, with 0.30 at either Y flank.
        nylon = nylon.cut(box(sign * 53.4, -124.2, 13.70, 7.0, 5.8, 6.0))
        # Trim the lower rail near the transition to the bevel.
        nylon = nylon.cut(box(sign * 57.32, -121.5, 12.90, 5.0, 31, 7.6))
        # Relieve the matching tapers at the nose without moving the glass land.
        nose = frame.intersect(box(sign * 31, -138, 14, 64, 14, 14))
        nylon = nylon.cut(nose.translate((-sign * 0.24, 0.29, 0.07)))
    nylon = nylon.clean()
    assert nylon.isValid() and len(nylon.Solids()) == 1
    for name, pad in bonds():
        for solid, dz in ((nylon, 0.20), (frame, -0.20)):
            v = pad.translate((0, 0, dz)).intersect(solid).Volume()
            print(name, dz, v, pad.Volume(), pad.intersect(solid).Volume(), flush=True)
            assert abs(v - pad.Volume()) < 1e-5 and pad.intersect(solid).Volume() < 1e-6
    cq.exporters.export(nylon, str(mech / "Parts/Frame-Nylon.step"))
    nylon.exportStl(
        str(mech / "Parts/Frame-Nylon.stl"),
        tolerance=0.015,
        angularTolerance=0.09,
        relative=False,
    )
