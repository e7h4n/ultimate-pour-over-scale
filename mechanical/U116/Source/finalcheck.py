from path import *
from shapely.geometry import Polygon, box as rectangle, Point, LineString
import shapely as sh

a = man(g["Frame"])


def sec(m, z):
    return sh.symmetric_difference_all(
        [Polygon(p).buffer(0) for p in m.slice(z).to_polygons()]
    )


for s in ["Frame", "G_cover", "Plate", "M_pcb", "R_pcb", "FilmL", "FilmR", "M_J6"]:
    print(s, g[s].bounds.round(4).ravel(), g[s].is_watertight)
for x in xs:
    print("ear hole ligament at", x)
    p = sec(a, 15.91)
    poly = [n for n in sh.get_parts(p) if n.distance(Point(x, -106.5)) < 1.26][0]
    print(round(poly.exterior.distance(Point(x, -106.5)) - 1.25, 4))
    pcb = sec(man(g["M_pcb"]), 17.15)
    loop = max(sh.get_parts(pcb), key=lambda v: v.area)
    for i in ["Nut_", "PI_"]:
        v = sec(man(g[i + str(xs.index(x))]), 19 if i == "Nut_" else 18.28)
        print(
            i,
            "outside",
            v.difference(Polygon(loop.exterior)).area,
            "seat",
            v.intersection(pcb).area,
            "area",
            v.area,
        )
s = sec(a, 20.249) - sec(a, 20.251)
for k in frame - {"Frame", "FilmL", "FilmR"}:
    b = g[k].bounds
    p = rectangle(*b[0, :2], *b[1, :2])
    print(k, "land", p.area, "unsupported", round((p - s).area, 7))
print(
    "H08 two stages - through bare opening while feeding, then after seating slide under web into J9"
)
path("H08 feed", {"H08_plug"}, frame, [(0, 51, 12), (0, 51, -3)])
path(
    "H08 to J9",
    {"H08_plug"},
    frame | main - {"M_J9"} | {"M2_0", "M2_1"},
    [(0, 51, -3), (0, 0, -3), (0, 0, 0)],
)
for k in ["H03", "H04", "H01.1", "H01.6"]:
    print(k, near(k, allkeys - {k}, 12))
# Pure closing + tilt, evaluate until first hard contact only. Rotate about mid-base in XY.
V = ["D02_Post", "D03_Post", "D01_PostSocket", "Frame", "H04", "H03"] + [
    "H01." + str(i) for i in range(1, 7)
]
V.extend(
    sorted(
        k
        for k in allkeys - rigid - stand - set(V)
        if not k.startswith("B0") and gap("Plate", k) < 1.45
    )
)
for ax in [[1, 0, 0], [0, 1, 0]]:
    for deg in [-0.2, -0.1, 0, 0.1, 0.2]:
        R = t.transformations.rotation_matrix(np.deg2rad(deg), ax)[:3, :3]
        piv = np.array([0.0, -55.0, 4.0])
        O["Plate"].setRotation(R)

        def dist(d):
            O["Plate"].setTranslation(piv - R @ piv + np.array([0.0, 0.0, d]))
            return np.array([gap("Plate", k) for k in V])

        low, high = 0, 0.95
        for i in range(12):
            mid = (low + high) / 2
            if min(dist(mid)) > 0:
                low = mid
            else:
                high = mid
        D = dist(low)
        print(
            ax,
            deg,
            "contact",
            V[np.argmin(D)],
            round(high, 4),
            "H04 H03 H01min",
            D[4:6].round(4),
            round(min(D[6:12]), 4),
        )
