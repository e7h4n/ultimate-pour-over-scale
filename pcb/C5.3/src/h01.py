"""DF52 mated exits to exit. C5.6 physical harness reference in mm."""

import csv

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.spatial.distance import cdist


def paths():
    # Six parallel 30 AWG wires across the rear bay, then below the cross rib.
    spine = np.array(
        [
            [-34.6, -3.4, 11.72],
            [-34.6, -5.6, 11.68],
            [-34.5, -12, 10.6],
            [-34.15, -19.46, 11.54],
            [-33.5, -26.2, 14.16],
            [-32.5, -33.25, 15.26],
            [-31.4, -39.93, 12.71],
            [-30.33, -46.24, 9.26],
            [-29.21, -53.18, 7.74],
            [-28.21, -60.33, 8.57],
            [-27.5, -67.41, 10.07],
            [-27.16, -74.49, 11.67],
            [-27.56, -81.68, 12.62],
            [-28.28, -88.9, 12.54],
            [-28.6, -91, 10.5],
            [-29.1, -93.3, 7.3],
            [-29.45, -95.1, 7.05],
            [-29.85, -97.8, 7.08],
            [-30.12, -100.1, 8.26],
            [-30.15, -100.75, 10.6],
            [-30.15, -100.8, 13.6],
            [-30.15, -101.55, 15.2],
            [-30.15, -102.7, 15.74],
            [-30.15, -103.7, 15.78],
        ]
    )
    u = np.cumsum([0, *np.linalg.norm(np.diff(spine, axis=0), axis=1)])
    guide = CubicSpline(u, spine)(np.linspace(0, u[-1], 600))
    return [guide + [(i - 2.5) * 0.8, 0, 0] for i in range(6)]


if __name__ == "__main__":
    import trimesh as tr

    scene = tr.load("../../mechanical/PCB-C5.3/Assembly.glb", process=False)
    a = paths()
    for i in range(5):
        assert cdist(a[i], a[i + 1]).min() > 0.56
    with open("Assembly/H01-guides.csv", "w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["name", "index", "X", "Y", "Z", "radius mm"])
        for i, b in enumerate(a):
            print(i + 1, np.linalg.norm(np.diff(b, axis=0), axis=1).sum())
            for j, q in enumerate(b):
                w.writerow(["H01." + str(i + 1), j, *np.round(q, 5), 0.28])
    pts = np.vstack(a)[::3]
    for k, m in scene.geometry.items():
        if k.startswith(("H01", "R_plug", "M_plug", "M_J2", "R_J2")):
            continue
        m.vertices = m.vertices[:, [0, 2, 1]] * [1000, -1000, 1000]
        lo, hi = m.bounds
        s = pts[((pts >= lo - 0.6) & (pts <= hi + 0.6)).all(axis=1)]
        if not len(s):
            continue
        _, d, _ = tr.proximity.closest_point(m, s)
        if d.min() < 0.65:
            print(k, round(d.min() - 0.28, 3), s[d.argmin()].round(2), flush=True)
