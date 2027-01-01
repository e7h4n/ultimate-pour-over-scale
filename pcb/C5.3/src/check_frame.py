"""STEP interference at sampled positions, bare frame only."""

from fit_guides import step

n = step("Parts/Frame-Nylon")
f = step("CNC/Frame")
for angle, shift, z in [(6, 1.55, 4), (6, 1.55, 0.48)] + [
    (j, 0.09 * j, 0.08 * j) for j in [6, 5, 4.5, 4, 3, 2, 1, 0.6, 0.3, 0.15, 0]
]:
    q = (
        n.rotate((0, -134, 16), (1, -134, 16), angle)
        .translate((0, shift, z))
        .intersect(f)
    )
    print(
        angle,
        shift,
        z,
        round(q.Volume(), 4),
        [
            (round(o.Volume(), 2), [round(v, 2) for v in o.Center().toTuple()])
            for o in q.Solids()
            if o.Volume() > 0.0001
        ][:10],
        flush=True,
    )
    assert q.Volume() < 0.001
