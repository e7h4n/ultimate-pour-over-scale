from model import *
import trimesh as tr

fixed = {k: obj(m) for k, m in g.items()}


def gap(a, b):
    return fcl.distance(a, b, fcl.DistanceRequest(), fcl.DistanceResult())


def sweep(name, plug, obstacles, points, limit):
    """Cartesian paths sampled every 0.10 mm or closer."""
    path = np.vstack(
        [
            np.linspace(a, b, 1 + int(np.ceil(np.linalg.norm(np.subtract(a, b)) * 10)))
            for a, b in pairwise(points)
        ]
    )
    lo, hi = plug.bounds + np.stack([path.min(0), path.max(0)])
    nearby = [
        k
        for k in obstacles
        if np.all(g[k].bounds[1] + 2 > lo) and np.all(g[k].bounds[0] - 2 < hi)
    ]
    moving = obj(plug)
    minima = {k: float("inf") for k in nearby}
    for xyz in path:
        moving.setTranslation(xyz)
        for k in nearby:
            minima[k] = min(minima[k], gap(moving, fixed[k]))
    close = sorted((round(v, 4), k) for k, v in minima.items())
    print(name, len(path), "poses", close[:5], flush=True)
    assert min(minima.values()) > limit, name


# H06 from bottom after locking ears before routing wires.
bench = {k for k in g if k.startswith(("M_", "Spk", "H08", "Bar", "Glue"))}
bench |= {"Frame", "FilmL", "FilmR", "M2_0", "M2_1", "C54_FPC", "Panel_BTB", "AMOLED"}
bench -= {"M_J7", "M_plug"}
for dz in (-0.05, 0, 0.05):
    sweep(
        f"J7 slim Z{dz:+.2f}",
        g["H06_plug"],
        bench,
        [(-3.4, 0.42, -18), (-3.4, 0.42, -5), (-3.4, 0, -5), (-3.4, 0, dz), (0, 0, dz)],
        0.02,
    )

# The bottom plate is installed last. The wrapped cell is already present at J3.
inside = set(g) - {"Plate", "Feet", "H02_plug"}
for plug, travel in [
    (g["H02_plug"], 4.0),
    (tr.creation.box([5.1, 5.8, 3.6]).apply_translation([39.95, -101.15, 14.60]), 4.0),
]:
    sweep(
        f"J3 envelope {plug.extents.round(2)}",
        plug,
        inside - {"M_J3"},
        [(0, travel, -18), (0, travel, 0), (0, 0, 0)],
        0.1,
    )

# Check the J5 approach before J4 occupies the side access channel.
sweep(
    "H04 to J5",
    g["P4"],
    inside - {"P3", "P4", "M_J5", "H03", "Sleeve", "H04"},
    [(-4, 12, -19), (-4, 12, 0), (-4, 0, 0), (0, 0, 0)],
    0.2,
)
sweep(
    "H03 to J4",
    g["P3"],
    inside - {"P3", "M_J4", "H03", "Sleeve"},
    [(-4, 0, -19), (-4, 0, 0), (0, 0, 0)],
    0.2,
)
for k in ("H06.1", "H06.2", "H04", "H03"):
    obstacles = {n for n in g if n.startswith(("M_", "M2_", "BoardScrew"))}
    obstacles |= {
        "Frame",
        "FilmL",
        "FilmR",
        "Plate",
        "H02_plug",
        "E_cell",
        "C01_PanBracket",
    }
    clear = sorted((round(gap(fixed[k], fixed[n]), 4), n) for n in obstacles)
    print(k, "installed", clear[:4])
    assert clear[0][0] > 0.1
