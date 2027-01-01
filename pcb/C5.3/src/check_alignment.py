"""Perturb the preassembled top on both axes. This is not a tolerance stack."""

import itertools
from fit_guides import step

n = step("Parts/Frame-Nylon")
f = step("CNC/Frame")
g = step("Parts/Glass")
for x, y in itertools.product((-0.10, 0.10), repeat=2):
    for z in (0.5, 0.05, 0):
        overlaps = [o.translate((x, y, z)).intersect(f).Volume() for o in (n, g)]
        print(
            "XYZ",
            x,
            y,
            z,
            "PA12 and glass vs shell mm3",
            *(round(v, 6) for v in overlaps),
            flush=True,
        )
        assert max(abs(v) for v in overlaps) < 1e-5
