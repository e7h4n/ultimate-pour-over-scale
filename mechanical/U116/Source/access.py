from model import *
from shapely.geometry import Polygon, Point, box as rect
import shapely as sh

a = man(g["Frame"])


def section(z):
    return sh.symmetric_difference_all(
        [Polygon(p).buffer(0) for p in a.slice(z).to_polygons()]
    )


for z in [17.251, 18.451, 18.961, 19.301, 20.249, 20.251]:
    s = section(z)
    from shapely.geometry import LineString

    # find material segments from new relief towards outside
    for y in [-137.37, -134, -111, -106.5]:
        print(
            z,
            y,
            sh.intersection(
                s,
                LineString([(50 if y < -110 else -14, y), (60 if y < -110 else -8, y)]),
            ).wkt[:200],
        )
    if 18.96 < z < 20.25:
        lines = sh.union_all([p.exterior for p in sh.get_parts(s) if p.area > 60])
        print(
            "min exterior to fold & corner tool",
            lines.distance(rect(53.8, -134.65, 55.28, -111.5)) - 1,
            lines.distance(Point(55.56, -137.37)) - 0.8,
        )
s = section(20.249) - section(20.251)
for b in [
    (-47, -139.94, 47, -138.25),
    (51, -91, 55.8, 1),
    (-55.8, -91, -51, 1),
    (-7.5, -67, 7.5, -64),
    (-7.5, -31, 7.5, -28),
    (-45, 4, -24, 11),
]:
    p = rect(*b)
    print("support", b, (p - s).area, p.area)
# +/-Z projection, more than 2 intersections => lateral access required
from trimesh.ray.ray_pyembree import RayMeshIntersector

o = RayMeshIntersector(g["Frame"])
for zone, x, X, y, Y, step in [
    ("case", -58, 58, -141.7, 14, 0.25),
    ("ear", -20, -8, -110, -94, 0.05),
    ("fold", 51, 58, -141, -110, 0.05),
]:
    q = np.mgrid[x + 0.013 : X : step, y + 0.017 : Y : step].reshape(2, -1).T
    hit, ii, j = o.intersects_location(
        np.c_[q, np.full(len(q), -1)],
        np.tile([0.0, 0.0, 1.0], (len(q), 1)),
        multiple_hits=True,
    )
    p = q[np.where(np.bincount(ii) >= 4)[0]]
    print(zone, "shadow count", len(p), "of", len(q))
    if len(p):
        print("bounds", p.min(0), p.max(0), "area", len(p) * step**2)
        from scipy import ndimage

        ids = np.round((p - p.min(0)) / step).astype(int)
        mask = np.zeros(ids.max(0) + 1)
        mask[tuple(ids.T)] = 1
        labels, n = ndimage.label(mask)
        for l in np.argsort(np.bincount(labels.ravel()))[::-1][1:9]:
            v = p[labels[tuple(ids.T)] == l]
            print("shadow region", v.min(0), v.max(0), len(v))
