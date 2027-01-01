"""C5.7 internal PA12 and switch cap edits. Never re-export the aluminium."""

import subprocess
import tempfile

from fit_guides import Path, box, cq, mech, step


def stock(part):
    # Start from the same unmodified solids even when rebuilding in place.
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "stock.step"
        path.write_bytes(
            subprocess.check_output(
                ["git", "show", f"3b39bfb:mechanical/Parts/{part}.step"]
            )
        )
        return cq.importers.importStep(str(path)).val()


if __name__ == "__main__":
    nylon = stock("Frame-Nylon")
    frame = step("CNC/Frame")
    for sign in (-1, 1):
        # Leave both pockets open outboard, with 0.30 at either Y flank.
        nylon = nylon.cut(box(sign * 53.4, -124.2, 13.70, 7.0, 5.8, 6.0))
        # Trim the lower rail near the transition to the bevel.
        nylon = nylon.cut(box(sign * 57.32, -121.5, 12.90, 5.0, 31, 7.6))
        # Relieve the matching tapers at the nose without moving the glass land.
        nose = frame.intersect(box(sign * 31, -138, 14, 64, 14, 14))
        nylon = nylon.cut(nose.translate((-sign * 0.24, 0.29, 0.07)))
    # Raise the local shoulder 0.85 towards the display, leaving 0.40 clear.
    for sign in (-1, 1):
        nylon = nylon.fuse(box(sign * 52.25, -136.01, 18.60, 3.2, 4.82, 1.0))
    nylon = nylon.clean()
    # Open the inner face to Y=10.15 for the SW1 plunger.
    cap = stock("REF_Btn").cut(box(-43.5, 9.075, 13.675, 3.50, 2.15, 3.55)).clean()
    for part in (nylon, cap):
        assert part.isValid() and len(part.Solids()) == 1
    cq.exporters.export(cap, str(mech / "Parts/REF_Btn.step"))
    cq.exporters.export(nylon, str(mech / "Parts/Frame-Nylon.step"))
    nylon.exportStl(
        str(mech / "Parts/Frame-Nylon.stl"),
        tolerance=0.015,
        angularTolerance=0.09,
        relative=False,
    )
